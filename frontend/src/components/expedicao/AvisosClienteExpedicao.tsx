import { useCallback, useEffect, useState } from 'react';
import { BellRing } from 'lucide-react';
import api, { apiErrorMessage } from '@/services/api/config';

type Aviso = {
  id: number;
  tipo_label: string;
  canal_label: string;
  destinatario: string;
  mensagem: string;
  registrado_por_nome: string;
  criado_em: string;
};

/**
 * Registro de aviso ao cliente (saída/entrega). Só registra que avisou,
 * por qual canal e a mensagem — nenhuma mensagem real é enviada.
 */
export function AvisosClienteExpedicao({ expedicaoId }: { expedicaoId: number }) {
  const [avisos, setAvisos] = useState<Aviso[]>([]);
  const [tipo, setTipo] = useState('SAIDA');
  const [canal, setCanal] = useState('WHATSAPP');
  const [destinatario, setDestinatario] = useState('');
  const [mensagem, setMensagem] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');
  const [ok, setOk] = useState('');

  const carregar = useCallback(() => {
    api
      .get<Aviso[]>(`expedicoes/${expedicaoId}/avisos-cliente/`)
      .then((r) => setAvisos(r.data))
      .catch(() => setAvisos([]));
  }, [expedicaoId]);

  useEffect(carregar, [carregar]);

  const registrar = async () => {
    setSalvando(true);
    setErro('');
    setOk('');
    try {
      await api.post(`expedicoes/${expedicaoId}/avisos-cliente/`, {
        tipo,
        canal,
        destinatario: destinatario.trim(),
        mensagem: mensagem.trim(),
      });
      setMensagem('');
      setOk('Aviso registrado. Nenhuma mensagem foi enviada pelo sistema.');
      carregar();
    } catch (e) {
      setErro(apiErrorMessage(e, { fallback: 'Não foi possível registrar o aviso.' }));
    } finally {
      setSalvando(false);
    }
  };

  return (
    <section className="erp-card space-y-4 p-4 sm:p-5" aria-label="Avisos ao cliente">
      <div>
        <h2 className="inline-flex items-center gap-1.5 text-sm font-semibold">
          <BellRing className="h-4 w-4 text-primary" /> Avisos ao cliente
        </h2>
        <p className="text-xs text-muted-foreground">
          Registre que o cliente foi avisado da saída ou da entrega. O sistema só registra — não envia mensagem.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <label className="text-xs font-medium">
          Tipo de aviso
          <select className="erp-select mt-1 w-full" value={tipo} onChange={(e) => setTipo(e.target.value)}>
            <option value="SAIDA">Aviso de saída</option>
            <option value="ENTREGA">Aviso de entrega</option>
            <option value="OCORRENCIA">Aviso de ocorrência</option>
            <option value="OUTRO">Outro aviso</option>
          </select>
        </label>
        <label className="text-xs font-medium">
          Canal usado
          <select className="erp-select mt-1 w-full" value={canal} onChange={(e) => setCanal(e.target.value)}>
            <option value="WHATSAPP">WhatsApp</option>
            <option value="EMAIL">E-mail</option>
            <option value="TELEFONE">Telefone</option>
            <option value="PESSOAL">Pessoalmente</option>
            <option value="OUTRO">Outro canal</option>
          </select>
        </label>
        <label className="text-xs font-medium sm:col-span-2">
          Quem foi avisado
          <input
            className="erp-input mt-1 w-full"
            value={destinatario}
            onChange={(e) => setDestinatario(e.target.value)}
            placeholder="Nome, telefone ou e-mail"
          />
        </label>
        <label className="text-xs font-medium sm:col-span-2 lg:col-span-3">
          Mensagem (vazio = texto padrão)
          <input
            className="erp-input mt-1 w-full"
            value={mensagem}
            onChange={(e) => setMensagem(e.target.value)}
            placeholder="Ex.: Seu pedido saiu e chega hoje à tarde."
          />
        </label>
        <div className="flex items-end">
          <button type="button" className="erp-btn-primary w-full sm:w-auto" disabled={salvando} onClick={() => void registrar()}>
            {salvando ? 'Registrando…' : 'Registrar aviso'}
          </button>
        </div>
      </div>

      {erro ? <p className="text-sm text-destructive" role="alert">{erro}</p> : null}
      {ok ? <p className="text-sm text-muted-foreground" role="status">{ok}</p> : null}

      {avisos.length ? (
        <ul className="divide-y divide-border">
          {avisos.map((a) => (
            <li key={a.id} className="py-2 text-sm">
              <span className="font-medium">{a.tipo_label}</span>{' '}
              <span className="text-muted-foreground">
                via {a.canal_label}
                {a.destinatario ? ` para ${a.destinatario}` : ''} ·{' '}
                {new Date(a.criado_em).toLocaleString('pt-BR')}
                {a.registrado_por_nome ? ` · ${a.registrado_por_nome}` : ''}
              </span>
              {a.mensagem ? <span className="block text-xs text-muted-foreground">{a.mensagem}</span> : null}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-xs text-muted-foreground">Nenhum aviso registrado nesta expedição ainda.</p>
      )}
    </section>
  );
}
