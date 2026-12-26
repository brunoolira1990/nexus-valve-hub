import { useCallback, useEffect, useMemo, useState } from 'react';
import { History, PackageCheck, Send } from 'lucide-react';
import { DataTable } from '@/components/nexus/DataTable';
import {
  contadorService,
  type ContadorRegistro,
} from '@/services/api/contador';
import {
  KpiCard,
  fmtData,
  inputClass,
  labelClass,
  mensagemErroApi,
} from '../estoque/shared';
import { competenciaAnterior } from './contadorShared';

const TIPOS = [
  { value: '', label: 'Todos os tipos' },
  { value: 'PACOTE_FECHAMENTO', label: 'Pacote de fechamento' },
  { value: 'XMLS', label: 'Exportação de XMLs' },
  { value: 'RELATORIO', label: 'Relatório' },
  { value: 'ENVIO_MANUAL', label: 'Envio manual' },
];

function fmtTamanho(bytes: number): string {
  if (!bytes) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/**
 * Histórico de downloads e envios ao contador. Download registra
 * sozinho (com hash); envio por e-mail/WhatsApp/portal é registrado
 * manualmente por quem enviou. Contador externo só visualiza.
 */
const ContadorHistoricoPage = () => {
  const inicial = useMemo(competenciaAnterior, []);
  const [registros, setRegistros] = useState<ContadorRegistro[]>([]);
  const [total, setTotal] = useState(0);
  const [busca, setBusca] = useState('');
  const [tipo, setTipo] = useState('');
  const [erro, setErro] = useState('');
  const [sucesso, setSucesso] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [formularioAberto, setFormularioAberto] = useState(false);

  const [ano, setAno] = useState(inicial.ano);
  const [mes, setMes] = useState(inicial.mes);
  const [canal, setCanal] = useState('EMAIL');
  const [destinatario, setDestinatario] = useState('');
  const [observacao, setObservacao] = useState('');

  const carregar = useCallback(async () => {
    try {
      const dados = await contadorService.historico({
        tipo: tipo || undefined,
        search: busca.trim() || undefined,
      });
      setRegistros(dados.results);
      setTotal(dados.count);
      setErro('');
    } catch (e) {
      setErro(mensagemErroApi(e, 'Não foi possível carregar o histórico.'));
    }
  }, [tipo, busca]);

  useEffect(() => {
    const timer = window.setTimeout(() => void carregar(), 250);
    return () => window.clearTimeout(timer);
  }, [carregar]);

  async function registrarEnvio() {
    setSalvando(true);
    setErro('');
    setSucesso('');
    try {
      await contadorService.registrarEnvio({
        ano,
        mes,
        canal,
        destinatario: destinatario.trim(),
        observacao: observacao.trim(),
      });
      setDestinatario('');
      setObservacao('');
      setSucesso('Envio registrado no histórico.');
      setFormularioAberto(false);
      await carregar();
    } catch (e) {
      setErro(
        mensagemErroApi(
          e,
          'Não foi possível registrar o envio. Contador externo tem acesso somente leitura.',
        ),
      );
    } finally {
      setSalvando(false);
    }
  }

  const pacotes = registros.filter((r) => r.tipo === 'PACOTE_FECHAMENTO').length;
  const envios = registros.filter((r) => r.tipo === 'ENVIO_MANUAL').length;

  return (
    <div className="w-full">
      <h1 className="nexus-heading-xl">Histórico do contador</h1>
      <p className="mt-1.5 max-w-[880px] text-[15.5px] text-muted-foreground">
        Quem baixou o quê, quando, de qual empresa e com qual hash — e os
        envios manuais ao contador. Serve de prova de entrega do fechamento.
      </p>

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}
      {sucesso ? (
        <p role="status" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-success">
          {sucesso}
        </p>
      ) : null}

      <section aria-label="Resumo do histórico" className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <KpiCard
          icon={<History className="h-4 w-4" />}
          label="Registros"
          value={String(total)}
          detail="no escopo da empresa selecionada"
        />
        <KpiCard
          icon={<PackageCheck className="h-4 w-4" />}
          label="Pacotes baixados"
          value={String(pacotes)}
          detail="na lista atual"
        />
        <KpiCard
          icon={<Send className="h-4 w-4" />}
          label="Envios manuais"
          value={String(envios)}
          detail="na lista atual"
        />
      </section>

      <div className="mt-6">
        <button
          type="button"
          aria-expanded={formularioAberto}
          onClick={() => setFormularioAberto((aberto) => !aberto)}
          className="rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white"
        >
          {formularioAberto ? 'Fechar formulário' : 'Registrar envio'}
        </button>
      </div>

      <section className="nexus-card mt-6 p-5" aria-label="Registros de downloads e envios">
        <div className="flex flex-wrap items-end gap-3">
          <label className={`${labelClass} min-w-[240px] flex-1`}>
            Buscar
            <input
              className={inputClass}
              value={busca}
              placeholder="Arquivo, destinatário ou observação"
              onChange={(e) => setBusca(e.target.value)}
            />
          </label>
          <label className={labelClass}>
            Tipo
            <select className={inputClass} value={tipo} onChange={(e) => setTipo(e.target.value)}>
              {TIPOS.map((opcao) => (
                <option key={opcao.value} value={opcao.value}>
                  {opcao.label}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="mt-4 overflow-x-auto">
          <DataTable className="min-w-[980px]">
            <thead>
              <tr>
                <th>Registro</th>
                <th>Empresa</th>
                <th>Competência / período</th>
                <th>Arquivos</th>
                <th>Tamanho</th>
                <th>Por quem</th>
                <th>Quando</th>
              </tr>
            </thead>
            <tbody>
              {registros.map((registro) => (
                <tr key={registro.id}>
                  <td>
                    <div className="min-w-[240px] max-w-[420px]">
                      <div className="truncate whitespace-nowrap text-[14.5px] font-semibold text-nexus-petrol" title={registro.nome_arquivo || registro.tipo_label}>
                        {registro.tipo_label}
                        {registro.canal_label ? ` · ${registro.canal_label}` : ''}
                      </div>
                      <div className="truncate text-xs text-muted-foreground" title={registro.observacao}>
                        {registro.nome_arquivo || registro.destinatario || registro.observacao || '—'}
                        {registro.sha256 ? ` · SHA-256 ${registro.sha256.slice(0, 12)}…` : ''}
                      </div>
                    </div>
                  </td>
                  <td>
                    <span className="block max-w-[220px] truncate whitespace-nowrap" title={registro.empresa_nome}>
                      {registro.empresa_nome}
                    </span>
                  </td>
                  <td className="whitespace-nowrap tabular-nums">
                    {registro.competencia ||
                      (registro.periodo_inicio && registro.periodo_fim
                        ? `${fmtData(registro.periodo_inicio)} a ${fmtData(registro.periodo_fim)}`
                        : '—')}
                  </td>
                  <td className="tabular-nums">{registro.total_arquivos || '—'}</td>
                  <td className="whitespace-nowrap tabular-nums">{fmtTamanho(registro.tamanho_bytes)}</td>
                  <td className="whitespace-nowrap">{registro.usuario_nome || '—'}</td>
                  <td className="whitespace-nowrap tabular-nums">
                    {registro.criado_em ? fmtData(registro.criado_em.slice(0, 10)) : '—'}
                  </td>
                </tr>
              ))}
              {registros.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-6 text-center text-muted-foreground">
                    Nenhum download ou envio registrado ainda. Baixe o pacote
                    de fechamento ou registre um envio acima.
                  </td>
                </tr>
              ) : null}
            </tbody>
          </DataTable>
        </div>
      </section>

      {formularioAberto ? (
        <section id="formulario-envio-contador" className="nexus-card mt-6 p-5" aria-label="Registrar envio ao contador">
          <h2 className="flex items-center gap-2 text-base font-semibold text-nexus-petrol">
            <Send className="h-4 w-4" aria-hidden /> Registrar envio ao contador
          </h2>
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
            <label className={labelClass}>
              Ano
              <input type="number" className={inputClass} value={ano} onChange={(e) => setAno(Number(e.target.value))} />
            </label>
            <label className={labelClass}>
              Mês
              <input type="number" min={1} max={12} className={inputClass} value={mes} onChange={(e) => setMes(Number(e.target.value))} />
            </label>
            <label className={labelClass}>
              Canal
              <select className={inputClass} value={canal} onChange={(e) => setCanal(e.target.value)}>
                <option value="EMAIL">E-mail</option>
                <option value="WHATSAPP">WhatsApp</option>
                <option value="PORTAL">Portal do contador</option>
                <option value="OUTRO">Outro</option>
              </select>
            </label>
            <label className={labelClass}>
              Destinatário
              <input
                className={inputClass}
                value={destinatario}
                placeholder="contador@escritorio.com.br"
                onChange={(e) => setDestinatario(e.target.value)}
              />
            </label>
            <label className={labelClass}>
              Observação
              <input
                className={inputClass}
                value={observacao}
                placeholder="Pacote de fechamento enviado"
                onChange={(e) => setObservacao(e.target.value)}
              />
            </label>
          </div>
          <button
            type="button"
            disabled={salvando}
            className="mt-4 inline-flex items-center gap-2 rounded-[10px] bg-nexus-petrol px-4 py-2 text-[14px] font-semibold text-white disabled:opacity-60"
            onClick={() => void registrarEnvio()}
          >
            <Send className="h-4 w-4" aria-hidden />
            {salvando ? 'Registrando…' : 'Registrar envio'}
          </button>
        </section>
      ) : null}
    </div>
  );
};

export default ContadorHistoricoPage;
