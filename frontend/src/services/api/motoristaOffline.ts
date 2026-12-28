import api from './config';
import type {
  DocumentosDisponiveis,
  ParadaRota,
  RotaMotorista,
} from '@/types/expedicao';

/**
 * Rota do motorista sem internet (27/12/2026).
 *
 * Ao abrir a rota com internet, ela fica guardada NESTE aparelho, só
 * para o motorista logado. Sem internet, a rota salva abre e tudo o
 * que ele faz (Saí, Cheguei, ocorrência, conferência, assinatura,
 * adicionar parada conhecida, mudar a ordem) fica guardado numa lista
 * de registros aguardando internet, com o horário real do aparelho e
 * uma chave única por registro. Quando a internet volta, os registros
 * são enviados sozinhos, na ordem; reenvio não duplica no escritório.
 *
 * Nada aqui guarda senha. Sair do sistema apaga rota e registros
 * guardados (a tela de sair avisa antes se houver registro pendente).
 * O service worker continua sem guardar /api/ — o que fica no aparelho
 * é só a rota desenhada para isso, não uma cópia genérica de dados.
 */

export type TipoRegistro =
  | 'sair'
  | 'chegar'
  | 'ocorrencia'
  | 'conferir'
  | 'concluir'
  | 'adicionar'
  | 'reordenar'
  | 'pedagio'
  | 'abastecimento'
  | 'quilometragem';

export type ArquivoGuardado = {
  nome: string;
  tipo: string;
  conteudo: string; // data URL (assinatura/foto/canhoto em papel)
};

export type RegistroPendente = {
  chave: string;
  usuario_id: number;
  tipo: TipoRegistro;
  rotulo: string;
  parada_id?: number;
  parada_nome?: string;
  criado_em: string; // horário real do aparelho (ISO)
  feito_sem_internet: boolean;
  payload: Record<string, unknown>;
  arquivos?: Record<string, ArquivoGuardado>;
  erro?: string;
  tentativas: number;
  /** Empresa escolhida na tela quando o registro foi feito (multiempresa). */
  empresa_ativa?: string;
};

export type RotaSalva = {
  usuario_id: number;
  data: string;
  rota: RotaMotorista;
  salvo_em: string; // última atualização vinda do escritório
};

export type AvisoRegistro = {
  id: string;
  usuario_id: number;
  texto: string;
  criado_em: string;
};

const EVENTO_FILA = 'nexus:motorista-registros';
const BANCO = 'nexus-motorista';
const LOJAS = ['rota', 'fila', 'documentos', 'avisos', 'despesas'] as const;
type Loja = (typeof LOJAS)[number];

// ---------------------------------------------------------------------------
// Quem está logado (só o número do usuário, lido do passe de entrada;
// nenhuma senha é guardada aqui)
// ---------------------------------------------------------------------------

export function usuarioAtualId(): number | null {
  try {
    const token = localStorage.getItem('access_token');
    if (!token) return null;
    const parte = token.split('.')[1];
    if (!parte) return null;
    const json = atob(parte.replace(/-/g, '+').replace(/_/g, '/'));
    const dados = JSON.parse(json) as { user_id?: number };
    return typeof dados.user_id === 'number' ? dados.user_id : null;
  } catch {
    return null;
  }
}

export function novaChaveRegistro(): string {
  try {
    return crypto.randomUUID();
  } catch {
    return `reg-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
  }
}

export function semInternetAgora(): boolean {
  return typeof navigator !== 'undefined' && !navigator.onLine;
}

// ---------------------------------------------------------------------------
// Guardar no aparelho: IndexedDB quando existe (aguenta foto/assinatura),
// senão o armazenamento simples do navegador.
// ---------------------------------------------------------------------------

function abrirBanco(): Promise<IDBDatabase | null> {
  return new Promise((resolve) => {
    try {
      if (typeof indexedDB === 'undefined') return resolve(null);
      const pedido = indexedDB.open(BANCO, 1);
      pedido.onupgradeneeded = () => {
        const db = pedido.result;
        LOJAS.forEach((loja) => {
          if (!db.objectStoreNames.contains(loja)) {
            db.createObjectStore(loja, { keyPath: 'chaveLoja' });
          }
        });
      };
      pedido.onsuccess = () => resolve(pedido.result);
      pedido.onerror = () => resolve(null);
    } catch {
      resolve(null);
    }
  });
}

type ItemLoja<T> = { chaveLoja: string; valor: T };

async function lojaGravar<T>(loja: Loja, chave: string, valor: T): Promise<void> {
  const db = await abrirBanco();
  if (!db) {
    try {
      localStorage.setItem(`motorista:${loja}:${chave}`, JSON.stringify(valor));
    } catch {
      // Aparelho sem espaço: a tela continua funcionando com internet.
    }
    return;
  }
  await new Promise<void>((resolve) => {
    const tx = db.transaction(loja, 'readwrite');
    tx.objectStore(loja).put({ chaveLoja: chave, valor } satisfies ItemLoja<T>);
    tx.oncomplete = () => resolve();
    tx.onerror = () => resolve();
  });
  db.close();
}

async function lojaLer<T>(loja: Loja, chave: string): Promise<T | null> {
  const db = await abrirBanco();
  if (!db) {
    try {
      const bruto = localStorage.getItem(`motorista:${loja}:${chave}`);
      return bruto ? (JSON.parse(bruto) as T) : null;
    } catch {
      return null;
    }
  }
  const valor = await new Promise<T | null>((resolve) => {
    const tx = db.transaction(loja, 'readonly');
    const pedido = tx.objectStore(loja).get(chave);
    pedido.onsuccess = () =>
      resolve(((pedido.result as ItemLoja<T> | undefined)?.valor ?? null) as T | null);
    pedido.onerror = () => resolve(null);
  });
  db.close();
  return valor;
}

async function lojaListar<T>(loja: Loja): Promise<T[]> {
  const db = await abrirBanco();
  if (!db) {
    const itens: T[] = [];
    try {
      for (let i = 0; i < localStorage.length; i += 1) {
        const chave = localStorage.key(i);
        if (chave?.startsWith(`motorista:${loja}:`)) {
          const bruto = localStorage.getItem(chave);
          if (bruto) itens.push(JSON.parse(bruto) as T);
        }
      }
    } catch {
      return [];
    }
    return itens;
  }
  const valores = await new Promise<T[]>((resolve) => {
    const tx = db.transaction(loja, 'readonly');
    const pedido = tx.objectStore(loja).getAll();
    pedido.onsuccess = () =>
      resolve(((pedido.result as ItemLoja<T>[]) || []).map((item) => item.valor));
    pedido.onerror = () => resolve([]);
  });
  db.close();
  return valores;
}

async function lojaApagar(loja: Loja, chave: string): Promise<void> {
  const db = await abrirBanco();
  if (!db) {
    try {
      localStorage.removeItem(`motorista:${loja}:${chave}`);
    } catch {
      // nada a fazer
    }
    return;
  }
  await new Promise<void>((resolve) => {
    const tx = db.transaction(loja, 'readwrite');
    tx.objectStore(loja).delete(chave);
    tx.oncomplete = () => resolve();
    tx.onerror = () => resolve();
  });
  db.close();
}

async function lojaLimpar(loja: Loja): Promise<void> {
  const db = await abrirBanco();
  if (!db) {
    try {
      const chaves: string[] = [];
      for (let i = 0; i < localStorage.length; i += 1) {
        const chave = localStorage.key(i);
        if (chave?.startsWith(`motorista:${loja}:`)) chaves.push(chave);
      }
      chaves.forEach((chave) => localStorage.removeItem(chave));
    } catch {
      // nada a fazer
    }
    return;
  }
  await new Promise<void>((resolve) => {
    const tx = db.transaction(loja, 'readwrite');
    tx.objectStore(loja).clear();
    tx.oncomplete = () => resolve();
    tx.onerror = () => resolve();
  });
  db.close();
}

function avisarMudanca() {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event(EVENTO_FILA));
  }
}

export function aoMudarRegistros(ouvinte: () => void): () => void {
  window.addEventListener(EVENTO_FILA, ouvinte);
  return () => window.removeEventListener(EVENTO_FILA, ouvinte);
}

// ---------------------------------------------------------------------------
// Rota salva e documentos conhecidos
// ---------------------------------------------------------------------------

/** Só guarda a rota do próprio motorista logado — nunca a de outro. */
export function rotaEhDoMotoristaLogado(rota: RotaMotorista): boolean {
  const usuario = rota.usuario_id ?? usuarioAtualId();
  if (!usuario) return false;
  if (rota.eh_motorista) return true;
  return rota.paradas.every(
    (p) => !p.motorista_usuario || p.motorista_usuario === usuario,
  );
}

export async function guardarRota(rota: RotaMotorista): Promise<void> {
  const usuario = rota.usuario_id ?? usuarioAtualId();
  if (!usuario || !rotaEhDoMotoristaLogado(rota)) return;
  const salva: RotaSalva = {
    usuario_id: usuario,
    data: rota.data,
    rota,
    salvo_em: new Date().toISOString(),
  };
  await lojaGravar('rota', `${usuario}:${rota.data}`, salva);
  await lojaGravar('rota', `${usuario}:ultima`, salva);
}

export async function lerRotaSalva(data?: string): Promise<RotaSalva | null> {
  const usuario = usuarioAtualId();
  if (!usuario) return null;
  const salva = await lojaLer<RotaSalva>(
    'rota',
    data ? `${usuario}:${data}` : `${usuario}:ultima`,
  );
  if (!salva || salva.usuario_id !== usuario) return null;
  if (data && salva.data !== data) return null;
  return salva;
}

/** Atualiza a rota salva com o que o motorista fez sem internet, para a
 * tela mostrar a verdade do aparelho (parada concluída continua
 * concluída ao reabrir sem internet). O horário da última atualização
 * do escritório não muda. */
export async function atualizarParadaNaRotaSalva(
  paradaId: number,
  mudar: (parada: ParadaRota) => ParadaRota,
): Promise<void> {
  const usuario = usuarioAtualId();
  if (!usuario) return;
  const todas = await lojaListar<RotaSalva>('rota');
  for (const salva of todas) {
    if (salva.usuario_id !== usuario) continue;
    if (!salva.rota.paradas.some((p) => p.id === paradaId)) continue;
    const paradas = salva.rota.paradas.map((p) => (p.id === paradaId ? mudar(p) : p));
    const concluidas = paradas.filter((p) =>
      ['ENTREGUE_CLIENTE', 'ENTREGUE_TRANSPORTADORA', 'RETIRADO_FORNECEDOR'].includes(
        p.status,
      ),
    ).length;
    const nova: RotaSalva = {
      ...salva,
      rota: {
        ...salva.rota,
        paradas,
        total_paradas: paradas.length,
        concluidas,
        pendentes: paradas.length - concluidas,
        coletas: paradas.filter((p) => p.eh_coleta).length,
        entregas: paradas.filter((p) => !p.eh_coleta).length,
      },
    };
    await lojaGravar('rota', `${usuario}:${salva.data}`, nova);
    const ultima = await lojaLer<RotaSalva>('rota', `${usuario}:ultima`);
    if (ultima?.data === salva.data) {
      await lojaGravar('rota', `${usuario}:ultima`, nova);
    }
  }
}

export async function guardarDocumentos(
  documentos: DocumentosDisponiveis,
): Promise<void> {
  const usuario = usuarioAtualId();
  if (!usuario) return;
  await lojaGravar('documentos', String(usuario), documentos);
}

export async function lerDocumentosGuardados(): Promise<DocumentosDisponiveis | null> {
  const usuario = usuarioAtualId();
  if (!usuario) return null;
  return lojaLer<DocumentosDisponiveis>('documentos', String(usuario));
}

export async function guardarDespesas(
  data: string,
  despesas: unknown,
): Promise<void> {
  const usuario = usuarioAtualId();
  if (!usuario) return;
  await lojaGravar('despesas', `${usuario}:${data}`, despesas);
}

export async function lerDespesasGuardadas<T>(data: string): Promise<T | null> {
  const usuario = usuarioAtualId();
  if (!usuario) return null;
  return lojaLer<T>('despesas', `${usuario}:${data}`);
}

// ---------------------------------------------------------------------------
// Registros aguardando internet
// ---------------------------------------------------------------------------

export async function listarRegistrosPendentes(): Promise<RegistroPendente[]> {
  const usuario = usuarioAtualId();
  if (!usuario) return [];
  const todos = await lojaListar<RegistroPendente>('fila');
  return todos
    .filter((r) => r.usuario_id === usuario)
    .sort((a, b) => a.criado_em.localeCompare(b.criado_em));
}

export async function guardarRegistro(
  registro: Omit<RegistroPendente, 'chave' | 'usuario_id' | 'tentativas'> &
    Partial<Pick<RegistroPendente, 'chave'>>,
): Promise<RegistroPendente> {
  const usuario = usuarioAtualId();
  if (!usuario) throw new Error('Entre no sistema para registrar a rota.');
  let empresaAtiva = '';
  try {
    empresaAtiva = localStorage.getItem('nexus_empresa_ativa') || '';
  } catch {
    empresaAtiva = '';
  }
  const completo: RegistroPendente = {
    ...registro,
    chave: registro.chave || novaChaveRegistro(),
    usuario_id: usuario,
    tentativas: 0,
    empresa_ativa: registro.empresa_ativa || empresaAtiva || undefined,
  };
  await lojaGravar('fila', completo.chave, completo);
  avisarMudanca();
  return completo;
}

export async function descartarRegistro(chave: string): Promise<void> {
  await lojaApagar('fila', chave);
  avisarMudanca();
}

async function marcarErroRegistro(
  registro: RegistroPendente,
  erro: string,
): Promise<void> {
  await lojaGravar('fila', registro.chave, {
    ...registro,
    erro,
    tentativas: registro.tentativas + 1,
  });
  avisarMudanca();
}

// ---------------------------------------------------------------------------
// Avisos para o motorista (ex.: parada já concluída no escritório)
// ---------------------------------------------------------------------------

export async function listarAvisos(): Promise<AvisoRegistro[]> {
  const usuario = usuarioAtualId();
  if (!usuario) return [];
  const todos = await lojaListar<AvisoRegistro>('avisos');
  return todos
    .filter((a) => a.usuario_id === usuario)
    .sort((a, b) => b.criado_em.localeCompare(a.criado_em));
}

export async function guardarAviso(texto: string): Promise<void> {
  const usuario = usuarioAtualId();
  if (!usuario || !texto.trim()) return;
  const aviso: AvisoRegistro = {
    id: novaChaveRegistro(),
    usuario_id: usuario,
    texto: texto.trim(),
    criado_em: new Date().toISOString(),
  };
  await lojaGravar('avisos', aviso.id, aviso);
  avisarMudanca();
}

export async function dispensarAviso(id: string): Promise<void> {
  await lojaApagar('avisos', id);
  avisarMudanca();
}

// ---------------------------------------------------------------------------
// Limpeza: sair do sistema apaga tudo do aparelho; outro usuário que
// entrar no mesmo aparelho não vê rota nem registros do anterior.
// ---------------------------------------------------------------------------

export async function apagarDadosDoAparelho(): Promise<void> {
  await Promise.all(LOJAS.map((loja) => lojaLimpar(loja)));
  avisarMudanca();
}

export async function apagarDadosDeOutrosUsuarios(): Promise<void> {
  const usuario = usuarioAtualId();
  if (!usuario) return;
  const rotas = await lojaListar<RotaSalva>('rota');
  for (const rota of rotas) {
    if (rota.usuario_id !== usuario) {
      await lojaApagar('rota', `${rota.usuario_id}:${rota.data}`);
      await lojaApagar('rota', `${rota.usuario_id}:ultima`);
    }
  }
  const fila = await lojaListar<RegistroPendente>('fila');
  for (const registro of fila) {
    if (registro.usuario_id !== usuario) await lojaApagar('fila', registro.chave);
  }
  const avisos = await lojaListar<AvisoRegistro>('avisos');
  for (const aviso of avisos) {
    if (aviso.usuario_id !== usuario) await lojaApagar('avisos', aviso.id);
  }
  const db = await abrirBanco();
  if (db) {
    const chaves = await new Promise<string[]>((resolve) => {
      const pedido = db.transaction('documentos', 'readonly').objectStore('documentos').getAllKeys();
      pedido.onsuccess = () => resolve((pedido.result as string[]) || []);
      pedido.onerror = () => resolve([]);
    });
    db.close();
    for (const chave of chaves) {
      if (chave !== String(usuario)) await lojaApagar('documentos', chave);
    }
  } else {
    try {
      const apagar: string[] = [];
      for (let i = 0; i < localStorage.length; i += 1) {
        const chave = localStorage.key(i);
        if (chave?.startsWith('motorista:documentos:') && chave !== `motorista:documentos:${usuario}`) {
          apagar.push(chave);
        }
      }
      apagar.forEach((chave) => localStorage.removeItem(chave));
    } catch {
      // nada a fazer
    }
  }
  avisarMudanca();
}

// ---------------------------------------------------------------------------
// Envio quando a internet volta
// ---------------------------------------------------------------------------

export function ehErroDeInternet(erro: unknown): boolean {
  const e = erro as { response?: unknown; code?: string };
  return !e?.response;
}

async function arquivoParaBlob(arquivo: ArquivoGuardado): Promise<Blob> {
  const resposta = await fetch(arquivo.conteudo);
  return resposta.blob();
}

export async function blobParaArquivoGuardado(
  blob: Blob,
  nome: string,
): Promise<ArquivoGuardado> {
  const conteudo = await new Promise<string>((resolve, reject) => {
    const leitor = new FileReader();
    leitor.onload = () => resolve(String(leitor.result));
    leitor.onerror = () => reject(leitor.error);
    leitor.readAsDataURL(blob);
  });
  return { nome, tipo: blob.type || 'application/octet-stream', conteudo };
}

type RespostaRegistro = {
  registro?: { repetido?: boolean; conflito?: boolean; mensagem?: string };
  [chave: string]: unknown;
};

async function enviarUm(registro: RegistroPendente): Promise<RespostaRegistro> {
  const comum = {
    chave_registro: registro.chave,
    registrado_em: registro.criado_em,
    sem_internet: registro.feito_sem_internet,
  };
  if (registro.tipo === 'concluir' || registro.tipo === 'pedagio' || registro.tipo === 'abastecimento') {
    const fd = new FormData();
    Object.entries({ ...registro.payload, ...comum }).forEach(([chave, valor]) => {
      if (valor !== undefined && valor !== null && valor !== '') {
        fd.append(chave, String(valor));
      }
    });
    for (const [campo, arquivo] of Object.entries(registro.arquivos || {})) {
      fd.append(campo, await arquivoParaBlob(arquivo), arquivo.nome);
    }
    const caminhoMultipart =
      registro.tipo === 'concluir'
        ? `motorista/paradas/${registro.parada_id}/concluir/`
        : registro.tipo === 'pedagio'
          ? 'motorista/pedagios/'
          : 'motorista/abastecimentos/';
    return (
      await api.post(caminhoMultipart, fd, {
        headers: {
          'Content-Type': 'multipart/form-data',
          ...(registro.empresa_ativa
            ? { 'X-Empresa-Id': registro.empresa_ativa }
            : {}),
        },
      })
    ).data as RespostaRegistro;
  }
  const caminho =
    registro.tipo === 'adicionar'
      ? 'motorista/rota/adicionar/'
      : registro.tipo === 'reordenar'
        ? 'motorista/rota/reordenar/'
        : registro.tipo === 'quilometragem'
          ? 'motorista/quilometragem/'
          : registro.tipo === 'conferir'
          ? `motorista/paradas/${registro.parada_id}/conferir-carga/`
          : `motorista/paradas/${registro.parada_id}/acao/`;
  return (
    await api.post(caminho, { ...registro.payload, ...comum }, {
      headers: registro.empresa_ativa
        ? { 'X-Empresa-Id': registro.empresa_ativa }
        : undefined,
    })
  ).data as RespostaRegistro;
}

let enviando: Promise<ResultadoEnvio> | null = null;

export type ResultadoEnvio = {
  enviados: number;
  restantes: number;
  semInternet: boolean;
  conflitos: string[];
};

/** Envia os registros guardados, na ordem em que foram feitos.
 * Sem internet, para e mantém tudo guardado. Registro recusado pelo
 * escritório fica na lista com o motivo, para tentar de novo — nada
 * some em silêncio. */
export function enviarRegistrosPendentes(): Promise<ResultadoEnvio> {
  if (enviando) return enviando;
  enviando = (async () => {
    let enviados = 0;
    const conflitos: string[] = [];
    let semInternet = semInternetAgora();
    if (!semInternet) {
      const pendentes = await listarRegistrosPendentes();
      for (const registro of pendentes) {
        try {
          const resposta = await enviarUm(registro);
          await lojaApagar('fila', registro.chave);
          enviados += 1;
          if (resposta?.registro?.conflito) {
            const texto =
              resposta.registro.mensagem ||
              'Um registro feito sem internet ficou guardado para o escritório conferir.';
            conflitos.push(texto);
            await guardarAviso(
              `${registro.rotulo}${registro.parada_nome ? ` — ${registro.parada_nome}` : ''}: ${texto}`,
            );
          }
          avisarMudanca();
        } catch (erro) {
          if (ehErroDeInternet(erro)) {
            semInternet = true;
            break;
          }
          const status = (erro as { response?: { status?: number } })?.response
            ?.status;
          if (status === 401) {
            // Sessão vencida: mantém tudo guardado para depois de entrar de novo.
            break;
          }
          const dados = (
            erro as { response?: { data?: { mensagem?: string; detail?: string } } }
          )?.response?.data;
          await marcarErroRegistro(
            registro,
            dados?.mensagem ||
              dados?.detail ||
              'O escritório não aceitou este registro. Confira e tente de novo.',
          );
        }
      }
    }
    const restantes = (await listarRegistrosPendentes()).length;
    return { enviados, restantes, semInternet, conflitos };
  })().finally(() => {
    enviando = null;
  });
  return enviando;
}

/** Liga o envio automático: ao voltar a internet e ao abrir a tela. */
export function ligarEnvioAutomatico(aoEnviar?: () => void): () => void {
  const tentar = () => {
    void enviarRegistrosPendentes().then((resultado) => {
      if (resultado.enviados > 0) aoEnviar?.();
    });
  };
  window.addEventListener('online', tentar);
  tentar();
  return () => window.removeEventListener('online', tentar);
}
