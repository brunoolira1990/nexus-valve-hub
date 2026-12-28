import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { toast } from 'sonner';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  ClipboardCheck,
  MapPin,
  Navigation,
  PackageCheck,
  PenLine,
  Phone,
  Plus,
  Route,
  Truck,
  UserPlus,
  MessageCircle,
  WifiOff,
} from 'lucide-react';
import { motoristaService } from '@/services/api/motorista';
import { DespesasRotaSection } from './DespesasRotaSection';
import { apiErrorMessage } from '@/services/api/config';
import {
  aoMudarRegistros,
  apagarDadosDeOutrosUsuarios,
  atualizarParadaNaRotaSalva,
  descartarRegistro,
  enviarRegistrosPendentes,
  guardarRota,
  lerDocumentosGuardados,
  lerRotaSalva,
  ligarEnvioAutomatico,
  listarAvisos,
  listarRegistrosPendentes,
  dispensarAviso,
  semInternetAgora,
  type AvisoRegistro,
  type RegistroPendente,
} from '@/services/api/motoristaOffline';
import {
  enderecoDaParadaServeParaNavegar,
  linkLigar,
  linkNavegarParada,
  trechosNavegarPelaRota,
  linkWazeParada,
  linkWhatsApp,
} from '@/lib/navegacaoRota';
import {
  formatarKm,
  sugerirMelhorRota,
  type SugestaoMelhorRota,
} from '@/lib/melhorRota';
import type {
  DocumentosDisponiveis,
  OpcaoMotorista,
  ParadaRota,
  RotaMotorista,
} from '@/types/expedicao';

/**
 * App do motorista (Onda 2) — celular primeiro, tipo Link Monitoramento:
 * rota do dia em ordem (coleta com pedido de compra, entrega com NF-e na
 * transportadora ou no cliente), navegar, saiu/chegou, ocorrência e
 * concluir com assinatura na tela. Motorista vê só a rota dele.
 */

const CONCLUIDA = ['ENTREGUE_CLIENTE', 'ENTREGUE_TRANSPORTADORA', 'RETIRADO_FORNECEDOR'];

function fmtQtd(v: string | number): string {
  const n = Number(v);
  return Number.isFinite(n) ? n.toLocaleString('pt-BR', { maximumFractionDigits: 3 }) : String(v);
}

function rotuloDestino(p: ParadaRota): string {
  if (p.eh_coleta) return 'Coleta no fornecedor';
  return p.destino_tipo === 'TRANSPORTADORA'
    ? 'Entrega na transportadora'
    : 'Entrega no cliente';
}

function horaCurta(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? ''
    : d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
}

function dataHoraCurta(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? ''
    : `${d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })} às ${horaCurta(iso)}`;
}

function documento(p: ParadaRota): string {
  const partes = [
    p.pedido_compra_numero ? `Pedido de compra ${p.pedido_compra_numero}` : '',
    p.nfe_saida_numero ? `NF-e ${p.nfe_saida_numero}` : '',
    p.pedido_venda_numero ? `Pedido ${p.pedido_venda_numero}` : '',
    p.volumes ? `${p.volumes} volume(s)` : '',
    p.peso_bruto ? `${p.peso_bruto} kg` : '',
  ].filter(Boolean);
  return partes.join(' · ');
}

export const MotoristaPage = () => {
  const agoraLocal = new Date();
  const hoje = `${agoraLocal.getFullYear()}-${String(agoraLocal.getMonth() + 1).padStart(2, '0')}-${String(agoraLocal.getDate()).padStart(2, '0')}`;
  const [searchParams] = useSearchParams();
  const [data, setData] = useState(searchParams.get('data') || hoje);
  const [rota, setRota] = useState<RotaMotorista | null>(null);
  const [opcoes, setOpcoes] = useState<OpcaoMotorista[]>([]);
  const [motoristaFiltro, setMotoristaFiltro] = useState(
    searchParams.get('motorista') || '',
  );
  const [erro, setErro] = useState('');
  const [ocupadoId, setOcupadoId] = useState<number | null>(null);
  const [ocorrenciaId, setOcorrenciaId] = useState<number | null>(null);
  const [ocorrenciaTexto, setOcorrenciaTexto] = useState('');
  const [adicionarAberto, setAdicionarAberto] = useState(false);
  const [abaDoc, setAbaDoc] = useState<'entregar' | 'coletar'>('entregar');
  const [buscaDoc, setBuscaDoc] = useState('');
  const [documentos, setDocumentos] = useState<DocumentosDisponiveis | null>(null);
  const [carregandoDoc, setCarregandoDoc] = useState(false);
  const [adicionando, setAdicionando] = useState(false);
  const [conferirId, setConferirId] = useState<number | null>(null);
  // Clique nunca fica morto: toda ação mostra o que está fazendo e,
  // se falhar, o motivo fica na tela (não só num aviso que some).
  const [ocupadoRotulo, setOcupadoRotulo] = useState('');
  const [erroAcao, setErroAcao] = useState('');
  const [reordenando, setReordenando] = useState(false);
  // Melhor rota: sugestão antes/depois aguardando confirmação — a ordem
  // manual continua valendo até a pessoa tocar em "Usar esta ordem".
  const [sugestaoMelhor, setSugestaoMelhor] = useState<SugestaoMelhorRota | null>(null);
  const [avisosMelhor, setAvisosMelhor] = useState<string[]>([]);
  const [ordenandoMelhor, setOrdenandoMelhor] = useState(false);
  const [oferecerReordenar, setOferecerReordenar] = useState(false);
  const [ordemAnterior, setOrdemAnterior] = useState<number[] | null>(null);
  const melhorRef = useRef<HTMLElement | null>(null);
  // Sem internet: rota salva neste aparelho + registros aguardando envio.
  const [semInternet, setSemInternet] = useState(semInternetAgora());
  const [usandoRotaSalva, setUsandoRotaSalva] = useState(false);
  const [rotaSalvaEm, setRotaSalvaEm] = useState('');
  const [pendentes, setPendentes] = useState<RegistroPendente[]>([]);
  const [avisos, setAvisos] = useState<AvisoRegistro[]>([]);
  const [enviandoPendentes, setEnviandoPendentes] = useState(false);
  const [descartandoChave, setDescartandoChave] = useState('');
  const adicionarRef = useRef<HTMLElement | null>(null);
  const conferirRef = useRef<HTMLDivElement | null>(null);
  const ocorrenciaRef = useRef<HTMLDivElement | null>(null);

  const mostrarPainel = (ref: React.RefObject<HTMLElement | null>) => {
    window.setTimeout(() => {
      ref.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' });
      ref.current
        ?.querySelector<HTMLElement>('input, textarea, button')
        ?.focus({ preventScroll: true });
    }, 60);
  };
  const [qtdMot, setQtdMot] = useState<Record<number, string>>({});
  const [motivoMot, setMotivoMot] = useState<Record<number, string>>({});

  const carregarDocumentos = useCallback(async (busca: string) => {
    if (semInternetAgora()) {
      // Sem internet só entram documentos que já estavam neste aparelho.
      const guardados = await lerDocumentosGuardados();
      setDocumentos(guardados);
      if (busca.trim()) {
        setErroAcao(
          'Precisa de internet para buscar documento novo. ' +
            'Abaixo estão os documentos que já estavam neste aparelho.',
        );
      }
      return;
    }
    setCarregandoDoc(true);
    try {
      setDocumentos(await motoristaService.documentos(busca));
    } catch (e) {
      const guardados = await lerDocumentosGuardados();
      if (guardados) {
        setDocumentos(guardados);
        setErroAcao(
          'Sem internet para buscar documento novo. ' +
            'Abaixo estão os documentos que já estavam neste aparelho.',
        );
      } else {
        toast.error(apiErrorMessage(e));
      }
    } finally {
      setCarregandoDoc(false);
    }
  }, []);

  const abrirAdicionar = () => {
    const abrir = !adicionarAberto;
    setAdicionarAberto(abrir);
    if (abrir) {
      void carregarDocumentos(buscaDoc);
      mostrarPainel(adicionarRef);
    }
  };

  const adicionar = async (
    documento_tipo: 'nfe' | 'pedido_compra',
    documento_id: number,
    destino_tipo?: 'CLIENTE' | 'TRANSPORTADORA',
    rotuloDocumento = '',
  ) => {
    setAdicionando(true);
    setErroAcao('');
    try {
      const resultado = await motoristaService.adicionarParada({
        documento_tipo,
        documento_id,
        destino_tipo,
        data,
        motorista_id:
          !rota?.eh_motorista && motoristaFiltro
            ? Number(motoristaFiltro)
            : undefined,
        rotulo: rotuloDocumento
          ? `Adicionar parada — ${rotuloDocumento}`
          : 'Adicionar parada',
      });
      toast.success(
        resultado.pendente
          ? 'Parada guardada neste aparelho — entra na rota sozinha quando a internet voltar.'
          : 'Parada adicionada à rota.',
      );
      setAdicionarAberto(false);
      if (!resultado.pendente) {
        await carregar();
        // Parada nova entra no fim; oferecer a melhor ordem sem mexer
        // sozinho na ordem que já estava montada.
        setOferecerReordenar(true);
      }
    } catch (e) {
      setErroAcao(apiErrorMessage(e));
      toast.error(apiErrorMessage(e));
    } finally {
      setAdicionando(false);
    }
  };

  const abrirConferir = (parada: ParadaRota) => {
    if (conferirId === parada.id) {
      setConferirId(null);
      return;
    }
    const qtds: Record<number, string> = {};
    parada.itens.forEach((item) => {
      const referencia = parada.eh_coleta
        ? item.quantidade_prevista
        : Number(item.quantidade_separada) > 0
          ? item.quantidade_separada
          : item.quantidade_prevista;
      qtds[item.id] = fmtQtd(
        item.motorista_conferido ? item.quantidade_motorista : referencia,
      );
    });
    setQtdMot(qtds);
    setMotivoMot({});
    setConferirId(parada.id);
    mostrarPainel(conferirRef);
  };

  const salvarConferencia = async (parada: ParadaRota) => {
    setOcupadoId(parada.id);
    setOcupadoRotulo('Registrando conferência…');
    setErroAcao('');
    try {
      const itensConferidos = parada.itens.map((item) => ({
        id: item.id,
        quantidade_motorista: (qtdMot[item.id] ?? '0').replace(',', '.'),
        divergencia_motivo: (motivoMot[item.id] || '').trim(),
      }));
      const divergencias = itensConferidos.filter(
        (item) => item.divergencia_motivo,
      ).length;
      const resultado = await motoristaService.conferirCarga(
        parada.id,
        itensConferidos,
        parada.destino_nome,
        parada.eh_coleta,
      );
      if (resultado.pendente) {
        // Mostra no aparelho o que foi conferido, mesmo sem internet.
        const agoraIso = new Date().toISOString();
        const aplicar = (p: ParadaRota): ParadaRota => {
          const itens = p.itens.map((item) => {
            const conferido = itensConferidos.find((i) => i.id === item.id);
            return conferido
              ? {
                  ...item,
                  quantidade_motorista: conferido.quantidade_motorista,
                  motorista_conferido: true,
                  motorista_conferido_em: agoraIso,
                  divergencia_motorista_motivo: conferido.divergencia_motivo,
                }
              : item;
          });
          return {
            ...p,
            itens,
            itens_motorista_conferidos: itens.filter((i) => i.motorista_conferido).length,
            divergencias:
              itens.filter((i) => i.divergencia_separacao_motivo).length +
              itens.filter((i) => i.divergencia_motorista_motivo).length,
            conferencia_motorista: {
              conferidos: itens.filter((i) => i.motorista_conferido).length,
              total: itens.length,
              por_nome: p.conferencia_motorista?.por_nome || '',
              em: agoraIso,
            },
          };
        };
        setRota((atual) =>
          atual
            ? { ...atual, paradas: atual.paradas.map((p) => (p.id === parada.id ? aplicar(p) : p)) }
            : atual,
        );
        await atualizarParadaNaRotaSalva(parada.id, aplicar);
        toast.success(
          'Conferência guardada neste aparelho — será enviada sozinha quando a internet voltar.',
        );
      } else {
        toast.success(
          divergencias
            ? `Conferência registrada com ${divergencias} divergência(s) apontada(s).`
            : 'Carga conferida, tudo certo.',
        );
        await carregar();
      }
      setConferirId(null);
    } catch (e) {
      setErroAcao(apiErrorMessage(e));
      toast.error(apiErrorMessage(e));
    } finally {
      setOcupadoId(null);
      setOcupadoRotulo('');
    }
  };

  const atualizarPendentes = useCallback(async () => {
    setPendentes(await listarRegistrosPendentes());
    setAvisos(await listarAvisos());
  }, []);

  const carregar = useCallback(async () => {
    try {
      const dados = await motoristaService.rota(
        data,
        motoristaFiltro ? Number(motoristaFiltro) : undefined,
      );
      setRota(dados);
      setUsandoRotaSalva(false);
      setErro('');
      const salva = await lerRotaSalva(data);
      setRotaSalvaEm(salva?.salvo_em || '');
    } catch (e) {
      // Sem internet: abre a rota guardada neste aparelho.
      const salva = motoristaFiltro ? null : await lerRotaSalva(data);
      if (salva) {
        setRota(salva.rota);
        setUsandoRotaSalva(true);
        setRotaSalvaEm(salva.salvo_em);
        setErro('');
      } else {
        setErro(
          semInternetAgora()
            ? 'Sem internet e nenhuma rota guardada neste aparelho para esta data. ' +
              'Abra a rota uma vez com internet para ela ficar guardada aqui.'
            : apiErrorMessage(e),
        );
      }
    }
  }, [data, motoristaFiltro]);

  useEffect(() => {
    void apagarDadosDeOutrosUsuarios();
    void atualizarPendentes();
    // Ao abrir e ao voltar a internet, envia sozinho o que ficou guardado.
    const desligar = ligarEnvioAutomatico(() => {
      void atualizarPendentes();
      void carregar();
    });
    const aoMudar = () => void atualizarPendentes();
    const pararDeOuvir = aoMudarRegistros(aoMudar);
    const ficouSem = () => setSemInternet(true);
    const voltou = () => {
      setSemInternet(false);
      void carregar();
    };
    window.addEventListener('offline', ficouSem);
    window.addEventListener('online', voltou);
    return () => {
      desligar();
      pararDeOuvir();
      window.removeEventListener('offline', ficouSem);
      window.removeEventListener('online', voltou);
    };
    // carregar entra pelo efeito abaixo; aqui só o envio automático.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [atualizarPendentes]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  useEffect(() => {
    motoristaService.opcoes().then(setOpcoes).catch(() => setOpcoes([]));
  }, []);

  const enviarAgora = async () => {
    setEnviandoPendentes(true);
    setErroAcao('');
    try {
      const resultado = await enviarRegistrosPendentes();
      await atualizarPendentes();
      if (resultado.enviados > 0) {
        toast.success(
          resultado.enviados === 1
            ? 'Registro enviado para o escritório.'
            : `${resultado.enviados} registros enviados para o escritório.`,
        );
        await carregar();
      } else if (resultado.semInternet) {
        toast.error('Ainda sem internet — os registros continuam guardados neste aparelho.');
      }
    } finally {
      setEnviandoPendentes(false);
    }
  };

  const agir = async (p: ParadaRota, acao: 'sair' | 'chegar' | 'ocorrencia') => {
    setOcupadoId(p.id);
    setOcupadoRotulo(
      acao === 'sair'
        ? 'Registrando saída…'
        : acao === 'chegar'
          ? 'Registrando chegada…'
          : 'Registrando ocorrência…',
    );
    setErroAcao('');
    try {
      const textoOcorrencia = ocorrenciaTexto.trim();
      const resultado = await motoristaService.acao(
        p.id, acao, textoOcorrencia, p.destino_nome,
      );
      setOcorrenciaId(null);
      setOcorrenciaTexto('');
      if (resultado.pendente) {
        const agoraIso = new Date().toISOString();
        const aplicar = (parada: ParadaRota): ParadaRota =>
          acao === 'sair'
            ? { ...parada, status: 'MOTORISTA_ENVIADO', status_label: 'Motorista enviado', saiu_em: agoraIso }
            : acao === 'chegar'
              ? { ...parada, status: 'CHEGOU_LOCAL', status_label: 'Chegou ao local', chegou_em: agoraIso }
              : { ...parada, status: 'OCORRENCIA', status_label: 'Ocorrência', ocorrencia_descricao: textoOcorrencia };
        setRota((atual) =>
          atual
            ? { ...atual, paradas: atual.paradas.map((parada) => (parada.id === p.id ? aplicar(parada) : parada)) }
            : atual,
        );
        await atualizarParadaNaRotaSalva(p.id, aplicar);
        toast.success(
          'Registro guardado neste aparelho — será enviado sozinho quando a internet voltar.',
        );
      } else {
        toast.success(
          acao === 'sair'
            ? 'Saída registrada.'
            : acao === 'chegar'
              ? 'Chegada registrada.'
              : 'Ocorrência registrada.',
        );
        await carregar();
      }
    } catch (e) {
      setErroAcao(apiErrorMessage(e));
      toast.error(apiErrorMessage(e));
    } finally {
      setOcupadoId(null);
      setOcupadoRotulo('');
    }
  };

  const mover = async (indice: number, delta: number) => {
    if (!rota || reordenando) return;
    const paradas = [...rota.paradas];
    const alvo = indice + delta;
    if (alvo < 0 || alvo >= paradas.length) return;
    [paradas[indice], paradas[alvo]] = [paradas[alvo], paradas[indice]];
    setRota({ ...rota, paradas });
    setReordenando(true);
    setErroAcao('');
    try {
      const resultado = await motoristaService.reordenar(paradas.map((p) => p.id));
      toast.success(
        resultado.pendente
          ? 'Ordem guardada neste aparelho — será enviada sozinha quando a internet voltar.'
          : 'Ordem da rota salva.',
      );
    } catch (e) {
      setErroAcao('Não foi possível reordenar a rota. A ordem anterior voltou.');
      toast.error(apiErrorMessage(e));
      await carregar();
    } finally {
      setReordenando(false);
    }
  };

  const pendentesRota = (rota?.paradas || []).filter(
    (p) => !CONCLUIDA.includes(p.status),
  );
  // Gestor vendo todos: paradas de motoristas diferentes não viram
  // uma rota só — escolher o motorista acima para ordenar/navegar.
  const motoristasNaRota = new Set(
    pendentesRota.map((p) => p.motorista_usuario),
  );
  const rotaDeVariosMotoristas = motoristasNaRota.size > 1;
  const trechosMapa = rota && !rotaDeVariosMotoristas
    ? trechosNavegarPelaRota(rota.paradas, rota.empresa_saida)
    : [];
  const semEnderecoMapa = pendentesRota.filter(
    (p) => !enderecoDaParadaServeParaNavegar(p),
  );

  const ordenarMelhorRota = async () => {
    if (!rota || ordenandoMelhor) return;
    setErroAcao('');
    setOferecerReordenar(false);
    if (pendentesRota.length < 2) {
      setErroAcao('A rota precisa de pelo menos 2 paradas pendentes para ordenar.');
      return;
    }
    if (rotaDeVariosMotoristas) {
      setErroAcao(
        'Estas paradas são de motoristas diferentes. Escolha o ' +
          'motorista acima para ordenar a rota dele.',
      );
      return;
    }
    const empresa = rota.empresa_saida;
    if (!empresa) {
      setErroAcao(
        'Estas paradas são de empresas diferentes. Escolha uma empresa ' +
          'para ordenar a rota saindo dela e voltando para ela.',
      );
      return;
    }
    if (!empresa.endereco_completo) {
      setErroAcao(
        `Falta o endereço completo da empresa ${empresa.nome} no cadastro ` +
          'para sair e voltar por ela. Complete rua e cidade em ' +
          'Cadastros > Empresas e tente de novo.',
      );
      return;
    }
    setOrdenandoMelhor(true);
    try {
      let paradas = rota.paradas;
      let empresaAtual = empresa;
      let avisos: string[] = [];
      let sugestao = sugerirMelhorRota(paradas, empresaAtual);
      const faltaLocalizar =
        !sugestao ||
        sugestao.semLocalizacao.some((p) => p.endereco_completo);
      if (faltaLocalizar) {
        if (semInternetAgora()) {
          if (!sugestao) {
            setErroAcao(
              'Precisa de internet para localizar os endereços desta rota ' +
                'pela primeira vez. Depois de localizados, ordenar funciona ' +
                'sem internet com a rota guardada neste aparelho.',
            );
            return;
          }
          avisos = [
            'Sem internet: endereço novo ainda não localizado ficou no fim ' +
              'da ordem. Com internet, toque em ordenar de novo para ' +
              'localizar e guardar.',
          ];
        } else {
          // Escritório localiza endereço novo uma vez e guarda; a
          // coordenada volta na rota e fica no aparelho.
          const preparada = await motoristaService.prepararMelhorRota({
            data,
            motorista_id:
              !rota.eh_motorista && motoristaFiltro
                ? Number(motoristaFiltro)
                : undefined,
          });
          const porId = new Map(preparada.paradas.map((p) => [p.id, p]));
          paradas = rota.paradas.map((p) => porId.get(p.id) || p);
          empresaAtual = preparada.empresa_saida;
          avisos = preparada.avisos;
          const rotaAtualizada = {
            ...rota,
            paradas,
            empresa_saida: empresaAtual,
          };
          setRota(rotaAtualizada);
          await guardarRota(rotaAtualizada);
          sugestao = sugerirMelhorRota(paradas, empresaAtual);
        }
      }
      if (!sugestao) {
        setErroAcao(
          'Não foi possível localizar o endereço da empresa no mapa. ' +
            'Confira rua, bairro, cidade e CEP no cadastro da empresa.',
        );
        return;
      }
      if (sugestao.semLocalizacao.length > 0 && avisos.length === 0) {
        avisos = [
          `Sem endereço completo para ordenar: ${sugestao.semLocalizacao
            .map((p) => p.destino_nome || p.codigo)
            .join(', ')}. Fica no fim da ordem — confira o endereço no cadastro.`,
        ];
      }
      if (sugestao.aproximada && !avisos.some((a) => a.includes('aproximada'))) {
        avisos = [
          ...avisos,
          'Ordem aproximada: algum endereço foi localizado pelo bairro ou ' +
            'pela faixa de CEP, porque o mapa não conhece a rua. No Google ' +
            'Maps o destino continua sendo o endereço completo.',
        ];
      }
      setAvisosMelhor(avisos);
      setSugestaoMelhor(sugestao);
      mostrarPainel(melhorRef);
    } catch (e) {
      setErroAcao(apiErrorMessage(e));
      toast.error(apiErrorMessage(e));
    } finally {
      setOrdenandoMelhor(false);
    }
  };

  const aplicarOrdem = async (ids: number[], rotuloSucesso: string) => {
    if (!rota || reordenando) return false;
    const porId = new Map(rota.paradas.map((p) => [p.id, p]));
    const paradas = ids
      .map((id) => porId.get(id))
      .filter((p): p is ParadaRota => Boolean(p));
    const rotaNova = { ...rota, paradas };
    setRota(rotaNova);
    setReordenando(true);
    setErroAcao('');
    try {
      const resultado = await motoristaService.reordenar(ids);
      await guardarRota(rotaNova);
      toast.success(
        resultado.pendente
          ? 'Ordem guardada neste aparelho — será enviada sozinha quando a internet voltar.'
          : rotuloSucesso,
      );
      return true;
    } catch (e) {
      setErroAcao('Não foi possível salvar a ordem. A ordem anterior voltou.');
      toast.error(apiErrorMessage(e));
      await carregar();
      return false;
    } finally {
      setReordenando(false);
    }
  };

  const usarMelhorOrdem = async () => {
    if (!rota || !sugestaoMelhor) return;
    const anterior = rota.paradas.map((p) => p.id);
    const ok = await aplicarOrdem(
      sugestaoMelhor.idsOrdemCompleta,
      'Rota ordenada pela melhor rota: sai da empresa, passa nas paradas e volta para a empresa.',
    );
    if (ok) {
      setOrdemAnterior(anterior);
      setSugestaoMelhor(null);
    }
  };

  const voltarOrdemAnterior = async () => {
    if (!ordemAnterior) return;
    const ok = await aplicarOrdem(ordemAnterior, 'Ordem anterior de volta.');
    if (ok) setOrdemAnterior(null);
  };

  const btn =
    'inline-flex min-h-[48px] flex-1 cursor-pointer touch-manipulation items-center justify-center gap-2 rounded-[12px] px-3 text-[15px] font-semibold active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50';
  const btnPrimario = `${btn} bg-nexus-orange text-white`;
  const btnSecundario = `${btn} border border-border bg-card text-nexus-ink`;

  return (
    <div className="mx-auto w-full max-w-[860px]">
      <h1 className="nexus-heading-xl">Rota do motorista</h1>
      <p className="mt-1.5 text-[15.5px] text-muted-foreground">
        Coletas com pedido de compra e entregas com NF-e (transportadora ou
        cliente), na ordem do dia. Conclua com a assinatura de quem recebeu
        direto na tela.
      </p>

      <div className="mt-5 flex flex-wrap items-end gap-3">
        <label className="block text-[13px] font-semibold text-nexus-ink">
          Data da rota
          <input
            type="date"
            value={data}
            onChange={(e) => setData(e.target.value)}
            className="mt-1 block min-h-[44px] rounded-[10px] border border-border bg-card px-3 text-[15px]"
          />
        </label>
        {!rota?.eh_motorista ? (
        <label className="block text-[13px] font-semibold text-nexus-ink">
          Motorista (gestor)
          <select
            value={motoristaFiltro}
            onChange={(e) => setMotoristaFiltro(e.target.value)}
            className="mt-1 block min-h-[44px] rounded-[10px] border border-border bg-card px-3 text-[15px]"
          >
            <option value="">Minha rota / todas</option>
            {opcoes.map((o) => (
              <option key={o.id} value={o.id}>
                {o.nome}
              </option>
            ))}
          </select>
        </label>
        ) : null}
        <button
          type="button"
          onClick={abrirAdicionar}
          aria-expanded={adicionarAberto}
          className="inline-flex min-h-[48px] cursor-pointer touch-manipulation items-center gap-2 rounded-[12px] bg-nexus-orange px-4 text-[15px] font-semibold text-white active:scale-[0.98]"
        >
          <Plus size={18} /> {adicionarAberto ? 'Fechar adicionar parada' : 'Adicionar parada'}
        </button>
        {!rota?.eh_motorista ? (
          <>
            <Link
              to="/colaboradores/novo?perfil=motorista"
              className="inline-flex min-h-[48px] cursor-pointer touch-manipulation items-center gap-2 rounded-[12px] border border-border bg-card px-4 text-[15px] font-semibold text-nexus-ink active:scale-[0.98]"
            >
              <UserPlus size={18} /> Cadastrar motorista
            </Link>
            <Link to="/expedicao" className="pb-2 text-[14px] font-semibold text-nexus-orange">
              Painel de expedição
            </Link>
          </>
        ) : null}
        <Link
          to="/expedicao/canhotos"
          className="pb-2 text-[14px] font-semibold text-nexus-orange"
        >
          Canhotos
        </Link>
        <Link
          to="/expedicao/pedagios-combustivel"
          className="pb-2 text-[14px] font-semibold text-nexus-orange"
        >
          Pedágios e combustível
        </Link>
        {rota && pendentesRota.length >= 2 ? (
          <button
            type="button"
            disabled={ordenandoMelhor || reordenando}
            onClick={() => void ordenarMelhorRota()}
            className="inline-flex min-h-[48px] cursor-pointer touch-manipulation items-center gap-2 rounded-[12px] border border-nexus-petrol bg-card px-4 text-[15px] font-semibold text-nexus-petrol active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Route size={18} />
            {ordenandoMelhor ? 'Localizando endereços…' : 'Ordenar pela melhor rota'}
          </button>
        ) : null}
        {trechosMapa.map((trecho) => (
          <a
            key={trecho.rotulo}
            href={trecho.link}
            target="_blank"
            rel="noreferrer"
            className="inline-flex min-h-[48px] cursor-pointer touch-manipulation items-center gap-2 rounded-[12px] bg-nexus-petrol px-4 text-[15px] font-semibold text-white active:scale-[0.98]"
          >
            <Navigation size={18} /> {trecho.rotulo}
          </a>
        ))}
      </div>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}
      {erroAcao ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-red-200 bg-red-50 p-3.5 text-[14.5px] font-semibold text-red-800">
          Não deu certo: {erroAcao}
        </p>
      ) : null}


      {rota && pendentesRota.length > 0 ? (
        <div className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14.5px] text-nexus-ink">
          {rota.empresa_saida?.endereco_completo ? (
            <p>
              <strong>Saída e volta:</strong> {rota.empresa_saida.nome} —{' '}
              {rota.empresa_saida.endereco}. "Navegar pela rota" abre o
              Google Maps com todas as paradas pendentes nessa ordem,
              saindo da empresa e voltando para ela.
            </p>
          ) : rota.empresa_saida ? (
            <p role="alert" className="font-semibold text-amber-800">
              Falta o endereço completo da empresa {rota.empresa_saida.nome}{' '}
              no cadastro para sair e voltar por ela. Complete rua e cidade
              em Cadastros &gt; Empresas. Por enquanto o mapa vai só entre
              as paradas.
            </p>
          ) : (
            <p role="alert" className="font-semibold text-amber-800">
              Estas paradas são de empresas diferentes. Escolha uma empresa
              para navegar saindo dela e voltando para ela.
            </p>
          )}
          {rotaDeVariosMotoristas ? (
            <p role="alert" className="mt-1.5 font-semibold text-amber-800">
              Estas paradas são de motoristas diferentes. Escolha o
              motorista acima para ordenar e navegar pela rota dele,
              saindo da empresa e voltando para ela.
            </p>
          ) : null}
          {semEnderecoMapa.length > 0 ? (
            <p className="mt-1.5 font-semibold text-amber-800">
              {semEnderecoMapa.length === 1
                ? '1 parada sem endereço completo não entra no mapa: '
                : `${semEnderecoMapa.length} paradas sem endereço completo não entram no mapa: `}
              {semEnderecoMapa.map((p) => p.destino_nome || p.codigo).join(', ')}.
            </p>
          ) : null}
          {trechosMapa.length > 1 ? (
            <p className="mt-1.5 text-muted-foreground">
              São muitas paradas para um link só do Google Maps: navegue
              pelo trecho 1 e depois pelo trecho 2 — cada um começa onde o
              anterior terminou e o último volta para a empresa.
            </p>
          ) : null}
        </div>
      ) : null}

      {oferecerReordenar && pendentesRota.length >= 2 && !sugestaoMelhor ? (
        <div className="mt-4 flex flex-wrap items-center gap-3 rounded-[12px] border border-sky-300 bg-sky-50 p-3.5">
          <p className="w-full min-w-0 text-[14.5px] font-semibold text-sky-950 sm:w-auto sm:flex-1">
            Parada adicionada no fim da rota. Quer ordenar pela melhor rota,
            saindo da empresa e voltando para ela?
          </p>
          <button
            type="button"
            disabled={ordenandoMelhor}
            onClick={() => void ordenarMelhorRota()}
            className="min-h-[44px] cursor-pointer touch-manipulation rounded-[10px] bg-nexus-petrol px-4 text-[14px] font-semibold text-white disabled:opacity-50"
          >
            {ordenandoMelhor ? 'Localizando endereços…' : 'Ordenar pela melhor rota'}
          </button>
          <button
            type="button"
            onClick={() => setOferecerReordenar(false)}
            className="min-h-[44px] cursor-pointer touch-manipulation rounded-[10px] border border-sky-300 bg-white px-4 text-[14px] font-semibold text-sky-950"
          >
            Agora não
          </button>
        </div>
      ) : null}

      {sugestaoMelhor ? (
        <section
          ref={melhorRef}
          aria-label="Melhor rota sugerida"
          className="nexus-card mt-4 scroll-mt-24 border-nexus-petrol p-4 sm:p-5"
        >
          <h2 className="flex items-center gap-2 text-[17px] font-bold text-nexus-ink">
            <Route size={19} /> Melhor rota sugerida
          </h2>
          <p className="mt-1 text-[14px] text-muted-foreground">
            Sai da empresa, passa nas paradas nesta ordem e volta para a
            empresa. Nada muda até você tocar em "Usar esta ordem" — e
            depois você continua podendo mudar com as setas de cada parada.
          </p>
          {sugestaoMelhor.mudou ? (
            <>
              <p className="mt-3 text-[15px] font-bold text-nexus-ink">
                Cerca de {formatarKm(sugestaoMelhor.kmDepois)} km no giro
                completo
                {sugestaoMelhor.kmAntes > sugestaoMelhor.kmDepois
                  ? ` — hoje são cerca de ${formatarKm(sugestaoMelhor.kmAntes)} km, economia de cerca de ${formatarKm(sugestaoMelhor.kmAntes - sugestaoMelhor.kmDepois)} km`
                  : ''}
                {' '}(estimativa pelo endereço, contando a volta).
              </p>
              <div className="mt-3 grid gap-4 sm:grid-cols-2">
                <div>
                  <h3 className="text-[13px] font-bold uppercase tracking-wide text-muted-foreground">
                    Ordem de agora
                  </h3>
                  <ol className="mt-1.5 space-y-1 text-[14.5px] text-nexus-ink">
                    {sugestaoMelhor.antes.map((p, i) => (
                      <li key={p.id}>
                        {i + 1}. {p.destino_nome || p.codigo}
                        {p.bairro || p.cidade
                          ? ` — ${[p.bairro, p.cidade].filter(Boolean).join(', ')}`
                          : ''}
                      </li>
                    ))}
                  </ol>
                </div>
                <div>
                  <h3 className="text-[13px] font-bold uppercase tracking-wide text-nexus-petrol">
                    Ordem sugerida
                  </h3>
                  <ol className="mt-1.5 space-y-1 text-[14.5px] font-semibold text-nexus-ink">
                    <li>Saída: {rota?.empresa_saida?.nome || 'empresa'}</li>
                    {sugestaoMelhor.depois.map((p, i) => (
                      <li key={p.id}>
                        {i + 1}. {p.destino_nome || p.codigo}
                        {p.bairro || p.cidade
                          ? ` — ${[p.bairro, p.cidade].filter(Boolean).join(', ')}`
                          : ''}
                        {sugestaoMelhor.semLocalizacao.some((x) => x.id === p.id)
                          ? ' (sem endereço completo para ordenar)'
                          : ''}
                      </li>
                    ))}
                    <li>Volta: {rota?.empresa_saida?.nome || 'empresa'}</li>
                  </ol>
                </div>
              </div>
            </>
          ) : (
            <p className="mt-3 text-[15px] font-semibold text-nexus-ink">
              A ordem atual já é a melhor pelo endereço — cerca de{' '}
              {formatarKm(sugestaoMelhor.kmDepois)} km saindo da empresa e
              voltando para ela.
            </p>
          )}
          {avisosMelhor.map((aviso) => (
            <p
              key={aviso}
              className="mt-2.5 rounded-[10px] bg-amber-50 p-2.5 text-[13.5px] font-semibold text-amber-800"
            >
              {aviso}
            </p>
          ))}
          <div className="mt-4 flex flex-wrap gap-2">
            {sugestaoMelhor.mudou ? (
              <button
                type="button"
                disabled={reordenando}
                onClick={() => void usarMelhorOrdem()}
                className="min-h-[48px] flex-1 cursor-pointer touch-manipulation rounded-[12px] bg-nexus-orange px-4 text-[15px] font-semibold text-white disabled:opacity-50"
              >
                {reordenando ? 'Salvando ordem…' : 'Usar esta ordem'}
              </button>
            ) : null}
            <button
              type="button"
              onClick={() => setSugestaoMelhor(null)}
              className="min-h-[48px] flex-1 cursor-pointer touch-manipulation rounded-[12px] border border-border bg-card px-4 text-[15px] font-semibold text-nexus-ink"
            >
              Manter ordem atual
            </button>
          </div>
        </section>
      ) : null}

      {ordemAnterior && !sugestaoMelhor ? (
        <div className="mt-4 flex flex-wrap items-center gap-3 rounded-[12px] border border-border bg-card p-3.5">
          <p className="w-full min-w-0 text-[14.5px] text-nexus-ink sm:w-auto sm:flex-1">
            Rota ordenada pela melhor rota. Se preferir, volte à ordem de
            antes — ou ajuste parada por parada com as setas.
          </p>
          <button
            type="button"
            disabled={reordenando}
            onClick={() => void voltarOrdemAnterior()}
            className="min-h-[44px] cursor-pointer touch-manipulation rounded-[10px] border border-border bg-card px-4 text-[14px] font-semibold text-nexus-ink disabled:opacity-50"
          >
            Voltar à ordem anterior
          </button>
          <button
            type="button"
            onClick={() => setOrdemAnterior(null)}
            className="min-h-[44px] cursor-pointer touch-manipulation rounded-[10px] px-3 text-[14px] font-semibold text-muted-foreground"
          >
            Fechar
          </button>
        </div>
      ) : null}

      {semInternet || usandoRotaSalva ? (
        <p role="status" className="mt-4 flex items-start gap-2 rounded-[12px] border border-amber-300 bg-amber-50 p-3.5 text-[14.5px] font-semibold text-amber-900">
          <WifiOff size={18} className="mt-0.5 shrink-0" />
          <span>
            Sem internet — mostrando a rota salva neste aparelho
            {rotaSalvaEm ? `, atualizada às ${horaCurta(rotaSalvaEm)}` : ''}.
            Você pode continuar trabalhando: Saí, Cheguei, ocorrência,
            conferência e assinatura ficam guardados aqui e são enviados
            sozinhos quando a internet voltar.
          </span>
        </p>
      ) : rotaSalvaEm && rota?.eh_motorista ? (
        <p className="mt-3 text-[13px] text-muted-foreground">
          Rota guardada neste aparelho, atualizada às {horaCurta(rotaSalvaEm)} —
          se ficar sem internet na rua, ela abre aqui do mesmo jeito.
        </p>
      ) : null}

      {pendentes.length > 0 ? (
        <section aria-label="Registros aguardando internet" className="nexus-card mt-4 border-amber-300 p-4">
          <div className="flex flex-wrap items-center gap-3">
            <p className="min-w-0 flex-1 text-[15px] font-bold text-nexus-ink">
              {pendentes.length === 1
                ? '1 registro aguardando internet — será enviado sozinho'
                : `${pendentes.length} registros aguardando internet — serão enviados sozinhos`}
            </p>
            <button
              type="button"
              disabled={enviandoPendentes}
              onClick={() => void enviarAgora()}
              className="min-h-[44px] cursor-pointer touch-manipulation rounded-[10px] bg-nexus-orange px-4 text-[14px] font-semibold text-white disabled:opacity-50"
            >
              {enviandoPendentes ? 'Enviando…' : 'Tentar enviar agora'}
            </button>
          </div>
          <ul className="mt-3 divide-y divide-border">
            {pendentes.map((registro) => (
              <li key={registro.chave} className="py-2.5">
                <p className="text-[14.5px] text-nexus-ink">
                  <strong>{registro.rotulo}</strong>
                  {registro.parada_nome ? ` — ${registro.parada_nome}` : ''}
                  <span className="text-muted-foreground">
                    {' '}· feito em {dataHoraCurta(registro.criado_em)}
                  </span>
                </p>
                {registro.erro ? (
                  <div className="mt-1.5">
                    <p role="alert" className="text-[13.5px] font-semibold text-red-800">
                      Não foi aceito: {registro.erro}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={enviandoPendentes}
                        onClick={() => void enviarAgora()}
                        className="min-h-[40px] cursor-pointer touch-manipulation rounded-[10px] border border-border bg-card px-3 text-[13.5px] font-semibold text-nexus-ink disabled:opacity-50"
                      >
                        Tentar de novo
                      </button>
                      {descartandoChave === registro.chave ? (
                        <>
                          <button
                            type="button"
                            onClick={() => {
                              void descartarRegistro(registro.chave).then(atualizarPendentes);
                              setDescartandoChave('');
                            }}
                            className="min-h-[40px] cursor-pointer touch-manipulation rounded-[10px] bg-red-700 px-3 text-[13.5px] font-semibold text-white"
                          >
                            Sim, descartar este registro
                          </button>
                          <button
                            type="button"
                            onClick={() => setDescartandoChave('')}
                            className="min-h-[40px] cursor-pointer touch-manipulation rounded-[10px] border border-border bg-card px-3 text-[13.5px] font-semibold text-nexus-ink"
                          >
                            Manter guardado
                          </button>
                        </>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setDescartandoChave(registro.chave)}
                          className="min-h-[40px] cursor-pointer touch-manipulation rounded-[10px] border border-border bg-card px-3 text-[13.5px] font-semibold text-red-800"
                        >
                          Descartar
                        </button>
                      )}
                    </div>
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {avisos.map((aviso) => (
        <div key={aviso.id} role="alert" className="mt-4 rounded-[12px] border border-sky-300 bg-sky-50 p-3.5 text-[14.5px] text-sky-950">
          <p>{aviso.texto}</p>
          <button
            type="button"
            onClick={() => void dispensarAviso(aviso.id).then(atualizarPendentes)}
            className="mt-2 min-h-[40px] cursor-pointer touch-manipulation rounded-[10px] border border-sky-300 bg-white px-3 text-[13.5px] font-semibold text-sky-950"
          >
            Entendi
          </button>
        </div>
      ))}

      {adicionarAberto ? (
        <section ref={adicionarRef} className="nexus-card mt-5 scroll-mt-24 p-4 sm:p-5" aria-label="Adicionar parada">
          <h2 className="text-[17px] font-bold text-nexus-ink">
            Com o que você está saindo?
          </h2>
          <p className="mt-1 text-[14px] text-muted-foreground">
            Escolha a nota para entregar ou o pedido de compra para coletar.
            Os itens vêm do documento.{' '}
            {rota?.eh_motorista
              ? 'A parada entra na sua rota.'
              : motoristaFiltro
                ? `A parada entra na rota de ${opcoes.find((o) => String(o.id) === motoristaFiltro)?.nome || 'motorista escolhido'}.`
                : 'Você está como gestor e nenhum motorista foi escolhido acima: a parada entra na sua rota. Para montar a rota de um motorista, escolha ele em "Motorista (gestor)" antes.'}
          </p>
          <div
            role="tablist"
            aria-label="Entregar ou coletar"
            className="mt-4 grid grid-cols-2 gap-2"
          >
            {(
              [
                ['entregar', 'Entregar', documentos?.notas.length],
                ['coletar', 'Coletar', documentos?.pedidos_compra.length],
              ] as const
            ).map(([aba, rotulo, total]) => (
              <button
                key={aba}
                type="button"
                role="tab"
                aria-selected={abaDoc === aba}
                onClick={() => setAbaDoc(aba)}
                className={`min-h-[52px] cursor-pointer touch-manipulation rounded-[12px] px-3 text-[16px] font-bold active:scale-[0.98] ${
                  abaDoc === aba
                    ? 'bg-nexus-orange text-white'
                    : 'border border-border bg-card text-nexus-ink'
                }`}
              >
                {rotulo}
                {typeof total === 'number' ? ` (${total})` : ''}
                <span className="block text-[12px] font-semibold opacity-80">
                  {aba === 'entregar'
                    ? 'notas fiscais para entregar'
                    : 'pedidos de compra para coletar'}
                </span>
              </button>
            ))}
          </div>
          {semInternet ? (
            <p role="status" className="mt-3 rounded-[10px] bg-amber-50 p-3 text-[14px] font-semibold text-amber-900">
              Sem internet: precisa de internet para buscar documento novo.
              Abaixo estão os documentos que já estavam neste aparelho —
              escolher um deles guarda a parada para entrar na rota quando
              a internet voltar.
            </p>
          ) : null}
          <div className="mt-3 flex gap-2">
            <input
              disabled={semInternet}
              aria-label={
                abaDoc === 'entregar'
                  ? 'Buscar nota ou cliente para entregar'
                  : 'Buscar pedido de compra ou fornecedor para coletar'
              }
              value={buscaDoc}
              onChange={(e) => setBuscaDoc(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') void carregarDocumentos(buscaDoc);
              }}
              placeholder={
                abaDoc === 'entregar'
                  ? 'Buscar nota ou cliente…'
                  : 'Buscar pedido ou fornecedor…'
              }
              className="min-h-[48px] flex-1 rounded-[10px] border border-border bg-card px-3 text-[15px]"
            />
            <button
              type="button"
              disabled={semInternet}
              title={semInternet ? 'Precisa de internet para buscar documento novo' : undefined}
              onClick={() => void carregarDocumentos(buscaDoc)}
              className="min-h-[48px] cursor-pointer touch-manipulation rounded-[10px] border border-border bg-card px-4 text-[15px] font-semibold text-nexus-ink active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50"
            >
              Buscar
            </button>
          </div>
          {!buscaDoc.trim() ? (
            <p className="mt-2 text-[12.5px] text-muted-foreground">
              Mostrando os documentos recentes pendentes. Para achar um
              documento antigo, busque pelo número ou nome.
            </p>
          ) : null}
          {carregandoDoc ? (
            <p className="mt-3 text-[14px] text-muted-foreground">Carregando documentos…</p>
          ) : documentos ? (
            <div className="mt-4">
              {abaDoc === 'entregar' ? (
              <div role="tabpanel" aria-label="Notas para entregar">
                <h3 className="text-[13px] font-bold uppercase tracking-wide text-muted-foreground">
                  Notas para entregar
                </h3>
                {documentos.notas.length === 0 ? (
                  <p className="mt-2 text-[14px] text-muted-foreground">
                    Nenhuma nota recente aguardando entrega. Busque pelo
                    número ou cliente para achar uma nota antiga, ou toque
                    em "Coletar" para ver os pedidos de compra.
                  </p>
                ) : (
                  <ul className="mt-2 divide-y divide-border">
                    {documentos.notas.map((nota) => (
                      <li key={nota.id} className="flex flex-wrap items-center gap-2 py-3">
                        <div className="min-w-0 flex-1">
                          <p className="font-semibold text-nexus-ink">
                            NF-e {nota.numero} · {nota.cliente_nome || 'Cliente'}
                          </p>
                          {nota.transportadora_nome ? (
                            <p className="text-[13px] text-muted-foreground">
                              Transportadora: {nota.transportadora_nome}
                            </p>
                          ) : null}
                          {nota.ja_na_rota ? (
                            <p className="text-[13px] font-semibold text-amber-700">
                              Já está na rota{nota.motorista_nome ? ` de ${nota.motorista_nome}` : ''} — não dá para adicionar de novo.
                            </p>
                          ) : null}
                        </div>
                        <button
                          type="button"
                          disabled={adicionando || nota.ja_na_rota}
                          title={nota.ja_na_rota ? 'Esta nota já está numa rota' : undefined}
                          onClick={() => void adicionar('nfe', nota.id, 'CLIENTE', `NF-e ${nota.numero} · ${nota.cliente_nome || 'Cliente'}`)}
                          className="min-h-[44px] cursor-pointer touch-manipulation rounded-[10px] bg-nexus-orange px-3 text-[14px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          {adicionando ? 'Adicionando…' : 'Entregar no cliente'}
                        </button>
                        {nota.transportadora_nome ? (
                          <button
                            type="button"
                            disabled={adicionando || nota.ja_na_rota}
                            title={nota.ja_na_rota ? 'Esta nota já está numa rota' : undefined}
                            onClick={() => void adicionar('nfe', nota.id, 'TRANSPORTADORA', `NF-e ${nota.numero} · ${nota.transportadora_nome}`)}
                            className="min-h-[44px] cursor-pointer touch-manipulation rounded-[10px] border border-border bg-card px-3 text-[14px] font-semibold text-nexus-ink disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            Na transportadora
                          </button>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              ) : (
              <div role="tabpanel" aria-label="Pedidos de compra para coletar">
                <h3 className="text-[13px] font-bold uppercase tracking-wide text-muted-foreground">
                  Pedidos de compra para coletar
                </h3>
                {documentos.pedidos_compra.length === 0 ? (
                  <p className="mt-2 text-[14px] text-muted-foreground">
                    Nenhum pedido de compra recente aguardando coleta.
                    Busque pelo número ou fornecedor para achar um pedido
                    antigo, ou toque em "Entregar" para ver as notas.
                  </p>
                ) : (
                  <ul className="mt-2 divide-y divide-border">
                    {documentos.pedidos_compra.map((pedido) => (
                      <li key={pedido.id} className="flex flex-wrap items-center gap-2 py-3">
                        <div className="min-w-0 flex-1">
                          <p className="font-semibold text-nexus-ink">
                            {pedido.numero} · {pedido.fornecedor_nome}
                          </p>
                          {pedido.ja_na_rota ? (
                            <p className="text-[13px] font-semibold text-amber-700">
                              Já está na rota{pedido.motorista_nome ? ` de ${pedido.motorista_nome}` : ''} — não dá para adicionar de novo.
                            </p>
                          ) : null}
                        </div>
                        <button
                          type="button"
                          disabled={adicionando || pedido.ja_na_rota}
                          title={pedido.ja_na_rota ? 'Este pedido já está numa rota' : undefined}
                          onClick={() => void adicionar('pedido_compra', pedido.id, undefined, `${pedido.numero} · ${pedido.fornecedor_nome}`)}
                          className="min-h-[44px] cursor-pointer touch-manipulation rounded-[10px] bg-nexus-orange px-3 text-[14px] font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          {adicionando ? 'Adicionando…' : 'Coletar no fornecedor'}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              )}
            </div>
          ) : null}
        </section>
      ) : null}

      {rota ? (
        <section
          className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4"
          aria-label="Resumo da rota"
        >
          {[
            ['Paradas', rota.total_paradas],
            ['Pendentes', rota.pendentes],
            ['Coletas', rota.coletas],
            ['Entregas', rota.entregas],
          ].map(([rotulo, valor]) => (
            <div key={String(rotulo)} className="nexus-card p-4">
              <p className="text-[12px] font-bold uppercase tracking-wide text-muted-foreground">
                {rotulo}
              </p>
              <p className="mt-1 text-[26px] font-extrabold tabular-nums text-nexus-ink">
                {valor}
              </p>
            </div>
          ))}
        </section>
      ) : null}

      {rota ? <DespesasRotaSection data={data} paradas={rota.paradas} /> : null}

      <div className="mt-5 space-y-4">
        {rota && rota.paradas.length === 0 ? (
          <div className="nexus-card p-6 text-center">
            <Truck className="mx-auto text-muted-foreground" size={32} />
            <p className="mt-2 text-[15px] text-muted-foreground">
              Nenhuma parada nesta data. Toque em "Adicionar parada" e
              escolha a nota ou o pedido de compra com que você está saindo.
            </p>
          </div>
        ) : null}

        {rota?.paradas.map((p, indice) => {
          const concluida = CONCLUIDA.includes(p.status);
          const ehDono =
            rota.eh_motorista ||
            !p.motorista_usuario ||
            !rota.usuario_id ||
            p.motorista_usuario === rota.usuario_id;
          const podeNavegar = enderecoDaParadaServeParaNavegar(p);
          return (
            <article key={p.id} className="nexus-card p-4 sm:p-5">
              <div className="flex items-start gap-3">
                <span
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-[16px] font-extrabold ${
                    concluida
                      ? 'bg-emerald-100 text-emerald-700'
                      : 'bg-orange-100 text-nexus-orange'
                  }`}
                >
                  {concluida ? <CheckCircle2 size={20} /> : indice + 1}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-[12px] font-bold uppercase tracking-wide text-nexus-orange">
                    {rotuloDestino(p)} · {p.status_label}
                  </p>
                  <h2 className="truncate text-[18px] font-bold text-nexus-ink">
                    {p.destino_nome || p.codigo}
                  </h2>
                  <p className="text-[14px] text-muted-foreground">{documento(p)}</p>
                  {p.endereco ? (
                    <p className="mt-1 flex items-start gap-1 text-[14px] text-nexus-ink">
                      <MapPin size={16} className="mt-0.5 shrink-0" /> {p.endereco}
                    </p>
                  ) : null}
                  {p.contato || p.telefone ? (
                    <p className="mt-1 flex flex-wrap items-center gap-2 text-[14px] text-muted-foreground">
                      <span>{p.contato}</span>
                      {p.telefone ? (
                        <>
                          <a href={linkLigar(p.telefone)} className="inline-flex min-h-[36px] items-center gap-1 rounded-[8px] border border-border bg-card px-2.5 font-semibold text-nexus-orange">
                            <Phone size={14} /> Ligar {p.telefone}
                          </a>
                          {linkWhatsApp(p.telefone) ? (
                            <a href={linkWhatsApp(p.telefone)} target="_blank" rel="noreferrer" className="inline-flex min-h-[36px] items-center gap-1 rounded-[8px] border border-border bg-card px-2.5 font-semibold text-emerald-700">
                              <MessageCircle size={14} /> WhatsApp
                            </a>
                          ) : null}
                        </>
                      ) : null}
                    </p>
                  ) : null}
                  {!concluida && !enderecoDaParadaServeParaNavegar(p) ? (
                    <p className="mt-2 rounded-[10px] bg-amber-50 p-2.5 text-[13.5px] font-semibold text-amber-800">
                      Sem endereço completo para ordenar e navegar nesta parada —
                      confira com o escritório antes de sair, para não ir
                      ao lugar errado.
                    </p>
                  ) : null}
                  {p.itens_total ? (
                    <p className="mt-1 text-[13px] text-muted-foreground">
                      Conferente: {p.conferencia_separacao?.conferidos ?? p.itens_conferidos}/{p.itens_total}
                      {p.conferencia_separacao?.por_nome
                        ? ` (${p.conferencia_separacao.por_nome})`
                        : ''}
                      {' · '}{ehDono ? 'Sua conferência' : 'Conferência do motorista'}: {p.conferencia_motorista?.conferidos ?? 0}/{p.itens_total}
                      {p.divergencias ? ` · ${p.divergencias} divergência(s) registrada(s)` : ''}
                    </p>
                  ) : (
                    <p className="mt-1 text-[13px] font-semibold text-amber-700">
                      Sem itens carregados do documento — confira com o escritório.
                    </p>
                  )}
                  {p.ocorrencia_descricao && p.status === 'OCORRENCIA' ? (
                    <p className="mt-2 rounded-[10px] bg-amber-50 p-2.5 text-[13.5px] text-amber-800">
                      Ocorrência: {p.ocorrencia_descricao}
                    </p>
                  ) : null}
                  {!ehDono ? (
                    <p className="mt-2 rounded-[10px] bg-sky-50 p-2.5 text-[13.5px] font-semibold text-sky-900">
                      Parada de {p.motorista_nome || 'outro motorista'}. Você está
                      como gestor: os botões abaixo funcionam e ficam registrados
                      no seu nome.
                    </p>
                  ) : null}
                </div>
                <div className="flex shrink-0 flex-col gap-1">
                  <button
                    type="button"
                    aria-label="Subir parada"
                    title={
                      indice === 0
                        ? 'Já é a primeira parada da rota'
                        : 'Subir esta parada na ordem da rota'
                    }
                    disabled={indice === 0 || reordenando}
                    onClick={() => void mover(indice, -1)}
                    className="cursor-pointer touch-manipulation rounded-[8px] border border-border p-2 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <ArrowUp size={16} />
                  </button>
                  <button
                    type="button"
                    aria-label="Descer parada"
                    title={
                      indice === (rota?.paradas.length ?? 1) - 1
                        ? 'Já é a última parada da rota'
                        : 'Descer esta parada na ordem da rota'
                    }
                    disabled={indice === (rota?.paradas.length ?? 1) - 1 || reordenando}
                    onClick={() => void mover(indice, 1)}
                    className="cursor-pointer touch-manipulation rounded-[8px] border border-border p-2 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <ArrowDown size={16} />
                  </button>
                  {(rota?.paradas.length ?? 0) <= 1 ? (
                    <span className="max-w-[72px] text-center text-[11px] leading-tight text-muted-foreground">
                      Só uma parada
                    </span>
                  ) : null}
                </div>
              </div>

              {!concluida ? (
                <div className="mt-4 flex flex-wrap gap-2">
                  {podeNavegar ? (
                    <>
                      <a
                        href={linkNavegarParada(p)}
                        target="_blank"
                        rel="noreferrer"
                        aria-label={`Navegar até ${p.destino_nome}`}
                        className={`${btn} bg-nexus-petrol text-white`}
                      >
                        <Navigation size={18} /> Navegar
                      </a>
                      <a
                        href={linkWazeParada(p)}
                        target="_blank"
                        rel="noreferrer"
                        aria-label={`Abrir no Waze até ${p.destino_nome}`}
                        className={btnSecundario}
                      >
                        <Navigation size={17} /> Waze
                      </a>
                    </>
                  ) : (
                    <button
                      type="button"
                      disabled
                      title="Endereço incompleto — confira com o escritório"
                      className={btnSecundario}
                    >
                      <Navigation size={17} /> Navegar (endereço incompleto)
                    </button>
                  )}
                  {p.status !== 'MOTORISTA_ENVIADO' && p.status !== 'CHEGOU_LOCAL' ? (
                    <button
                      type="button"
                      disabled={ocupadoId === p.id}
                      aria-busy={ocupadoId === p.id}
                      onClick={() => void agir(p, 'sair')}
                      className={btnSecundario}
                    >
                      <Truck size={17} />{' '}
                      {ocupadoId === p.id && ocupadoRotulo ? ocupadoRotulo : 'Saí'}
                    </button>
                  ) : null}
                  {p.status !== 'CHEGOU_LOCAL' ? (
                    <button
                      type="button"
                      disabled={ocupadoId === p.id}
                      aria-busy={ocupadoId === p.id}
                      onClick={() => void agir(p, 'chegar')}
                      className={btnSecundario}
                    >
                      <MapPin size={17} />{' '}
                      {ocupadoId === p.id && ocupadoRotulo ? ocupadoRotulo : 'Cheguei'}
                    </button>
                  ) : null}
                  <Link to={`/expedicao/motorista/${p.id}/assinar`} className={btnPrimario}>
                    {p.eh_coleta ? <PackageCheck size={17} /> : <PenLine size={17} />}
                    {p.eh_coleta ? 'Coletar e assinar' : 'Entregar e assinar'}
                  </Link>
                  {p.itens_total ? (
                    <button
                      type="button"
                      aria-expanded={conferirId === p.id}
                      onClick={() => abrirConferir(p)}
                      className={btnSecundario}
                    >
                      <ClipboardCheck size={17} />
                      {conferirId === p.id
                        ? 'Fechar conferência'
                        : p.eh_coleta
                          ? 'Conferir coleta'
                          : 'Conferir carga'}
                    </button>
                  ) : null}
                  <button
                    type="button"
                    aria-expanded={ocorrenciaId === p.id}
                    onClick={() => {
                      const abrir = ocorrenciaId !== p.id;
                      setOcorrenciaId(abrir ? p.id : null);
                      if (abrir) mostrarPainel(ocorrenciaRef);
                    }}
                    className={btnSecundario}
                  >
                    <AlertTriangle size={17} />{' '}
                    {ocorrenciaId === p.id ? 'Fechar ocorrência' : 'Ocorrência'}
                  </button>
                </div>
              ) : (
                <p className="mt-3 text-[14px] font-semibold text-emerald-700">
                  {p.eh_coleta
                    ? 'Coleta concluída com assinatura.'
                    : `Entrega concluída${p.nfe_entregue_em ? ' — NF-e marcada como entregue' : ''}.`}
                </p>
              )}

              {conferirId === p.id ? (
                <div ref={conferirRef} className="mt-4 scroll-mt-24 rounded-[12px] border border-border p-3.5">
                  <h3 className="text-[15px] font-bold text-nexus-ink">
                    {p.eh_coleta
                      ? 'Confira o que você está retirando'
                      : 'Confira a carga que você está levando'}
                  </h3>
                  <p className="mt-1 text-[13.5px] text-muted-foreground">
                    {p.eh_coleta
                      ? 'Quantidade do pedido de compra ao lado. Se vier diferente, aponte o motivo e siga — fica registrado.'
                      : 'Quantidade separada pelo conferente ao lado. Se estiver diferente, aponte o motivo e siga — fica registrado.'}
                  </p>
                  <ul className="mt-3 space-y-3">
                    {p.itens.map((item) => {
                      const referencia = p.eh_coleta
                        ? item.quantidade_prevista
                        : Number(item.quantidade_separada) > 0
                          ? item.quantidade_separada
                          : item.quantidade_prevista;
                      const qtd = qtdMot[item.id] ?? fmtQtd(referencia);
                      const divergente =
                        Number(String(qtd).replace(',', '.')) !== Number(referencia);
                      return (
                        <li key={item.id} className="rounded-[10px] bg-muted/40 p-3">
                          <p className="text-[14.5px] font-semibold text-nexus-ink">
                            {item.descricao}
                          </p>
                          <p className="text-[13px] text-muted-foreground">
                            {p.eh_coleta ? 'Pedido' : 'Separado'}: {fmtQtd(referencia)} {item.unidade}
                            {item.lote_corrida ? ` · lote/corrida ${item.lote_corrida}` : ''}
                            {item.conferido && item.conferido_por_nome
                              ? ` · conferente: ${item.conferido_por_nome}`
                              : ''}
                          </p>
                          {item.divergencia_separacao_motivo ? (
                            <p className="mt-1 text-[13px] font-semibold text-amber-700">
                              Divergência do conferente: {item.divergencia_separacao_motivo}
                            </p>
                          ) : null}
                          <label className="mt-2 block text-[13px] font-semibold text-nexus-ink">
                            Quantidade conferida ({item.unidade})
                            <input
                              aria-label={`Quantidade conferida de ${item.descricao}`}
                              inputMode="decimal"
                              value={qtd}
                              onChange={(e) =>
                                setQtdMot((prev) => ({ ...prev, [item.id]: e.target.value }))
                              }
                              className="mt-1 block min-h-[48px] w-36 rounded-[10px] border border-border bg-card px-3 text-[16px] tabular-nums"
                            />
                          </label>
                          {divergente ? (
                            <label className="mt-2 block text-[13px] font-semibold text-amber-800">
                              Motivo da divergência
                              <input
                                aria-label={`Motivo da divergência de ${item.descricao}`}
                                value={motivoMot[item.id] || ''}
                                onChange={(e) =>
                                  setMotivoMot((prev) => ({ ...prev, [item.id]: e.target.value }))
                                }
                                placeholder="Ex.: faltou 1 caixa, item avariado ficou…"
                                className="mt-1 block min-h-[48px] w-full rounded-[10px] border border-amber-300 bg-card px-3 text-[15px]"
                              />
                            </label>
                          ) : null}
                        </li>
                      );
                    })}
                  </ul>
                  <button
                    type="button"
                    disabled={ocupadoId === p.id}
                    aria-busy={ocupadoId === p.id}
                    onClick={() => void salvarConferencia(p)}
                    className={`${btnPrimario} mt-3 w-full`}
                  >
                    <ClipboardCheck size={17} />{' '}
                    {ocupadoId === p.id && ocupadoRotulo
                      ? ocupadoRotulo
                      : ehDono
                        ? 'Registrar minha conferência'
                        : 'Registrar conferência do motorista'}
                  </button>
                </div>
              ) : null}

              {ocorrenciaId === p.id ? (
                <div ref={ocorrenciaRef} className="mt-3 scroll-mt-24">
                  <label className="block text-[13px] font-semibold text-nexus-ink">
                    O que aconteceu?
                    <textarea
                      value={ocorrenciaTexto}
                      onChange={(e) => setOcorrenciaTexto(e.target.value)}
                      rows={3}
                      className="mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[15px]"
                      placeholder="Ex.: cliente fechado, mercadoria não pronta, endereço não localizado…"
                    />
                  </label>
                  {!ocorrenciaTexto.trim() ? (
                    <p className="mt-2 text-[13px] font-semibold text-muted-foreground">
                      Escreva o que aconteceu para liberar o registro.
                    </p>
                  ) : null}
                  <button
                    type="button"
                    disabled={ocupadoId === p.id || !ocorrenciaTexto.trim()}
                    aria-busy={ocupadoId === p.id}
                    onClick={() => void agir(p, 'ocorrencia')}
                    className={`${btnPrimario} mt-2 w-full`}
                  >
                    {ocupadoId === p.id && ocupadoRotulo
                      ? ocupadoRotulo
                      : 'Registrar ocorrência'}
                  </button>
                </div>
              ) : null}
            </article>
          );
        })}
      </div>
    </div>
  );
};

export default MotoristaPage;
