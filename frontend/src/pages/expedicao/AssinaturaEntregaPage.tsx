import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { toast } from 'sonner';
import { Camera, Eraser, PenLine, WifiOff } from 'lucide-react';
import { motoristaService } from '@/services/api/motorista';
import { apiErrorMessage } from '@/services/api/config';
import {
  atualizarParadaNaRotaSalva,
  lerRotaSalva,
  semInternetAgora,
} from '@/services/api/motoristaOffline';
import type { ParadaRota } from '@/types/expedicao';

/**
 * Canhoto assinado na tela do entregador (Onda 2): quem recebe assina
 * com o dedo no celular do motorista, com nome/documento, foto opcional
 * e localização. Ao confirmar, a NF-e fica marcada ENTREGUE (cliente ou
 * transportadora). Upload do canhoto em papel continua como alternativa.
 */
export const AssinaturaEntregaPage = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const desenhando = useRef(false);
  const [parada, setParada] = useState<ParadaRota | null>(null);
  const [nome, setNome] = useState('');
  const [documento, setDocumento] = useState('');
  const [observacao, setObservacao] = useState('');
  const [foto, setFoto] = useState<File | null>(null);
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [assinou, setAssinou] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState('');
  const [semInternet, setSemInternet] = useState(semInternetAgora());

  useEffect(() => {
    const ficouSem = () => setSemInternet(true);
    const voltou = () => setSemInternet(false);
    window.addEventListener('offline', ficouSem);
    window.addEventListener('online', voltou);
    motoristaService
      .rota()
      .then((rota) => {
        const achada = rota.paradas.find((p) => p.id === Number(id));
        if (achada) setParada(achada);
      })
      .catch(async () => {
        // Sem internet: a parada vem da rota guardada neste aparelho.
        const salva = await lerRotaSalva();
        const achada = salva?.rota.paradas.find((p) => p.id === Number(id));
        if (achada) setParada(achada);
      });
    return () => {
      window.removeEventListener('offline', ficouSem);
      window.removeEventListener('online', voltou);
    };
  }, [id]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = '#1f3552';
    ctx.lineWidth = 3;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
  }, []);

  const posicao = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current!;
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((e.clientX - rect.left) / rect.width) * canvas.width,
      y: ((e.clientY - rect.top) / rect.height) * canvas.height,
    };
  };

  const comecar = (e: React.PointerEvent<HTMLCanvasElement>) => {
    e.preventDefault();
    const ctx = canvasRef.current?.getContext('2d');
    if (!ctx) return;
    const { x, y } = posicao(e);
    ctx.beginPath();
    ctx.moveTo(x, y);
    desenhando.current = true;
    setAssinou(true);
  };

  const mover = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!desenhando.current) return;
    e.preventDefault();
    const ctx = canvasRef.current?.getContext('2d');
    if (!ctx) return;
    const { x, y } = posicao(e);
    ctx.lineTo(x, y);
    ctx.stroke();
  };

  const limpar = () => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx) return;
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    setAssinou(false);
  };

  const confirmar = async () => {
    if (!nome.trim()) {
      setErro('Informe o nome de quem recebeu/entregou.');
      return;
    }
    if (!assinou && !arquivo) {
      setErro('Peça a assinatura na tela ou anexe o canhoto assinado.');
      return;
    }
    setSalvando(true);
    setErro('');
    try {
      const assinatura = assinou
        ? await new Promise<Blob | null>((resolve) =>
            canvasRef.current?.toBlob(resolve, 'image/png'),
          )
        : null;
      const resultado = await motoristaService.concluir(Number(id), {
        recebedor_nome: nome.trim(),
        recebedor_documento: documento.trim(),
        observacao: observacao.trim(),
        assinatura,
        foto,
        arquivo,
        parada_nome: parada?.destino_nome || '',
        eh_coleta: parada?.eh_coleta,
      });
      if (resultado.pendente) {
        // A rota guardada no aparelho já mostra a parada concluída.
        const agoraIso = new Date().toISOString();
        await atualizarParadaNaRotaSalva(Number(id), (p) => ({
          ...p,
          status: p.eh_coleta
            ? 'RETIRADO_FORNECEDOR'
            : p.destino_tipo === 'TRANSPORTADORA'
              ? 'ENTREGUE_TRANSPORTADORA'
              : 'ENTREGUE_CLIENTE',
          status_label: p.eh_coleta
            ? 'Retirado fornecedor'
            : p.destino_tipo === 'TRANSPORTADORA'
              ? 'Entregue transportadora'
              : 'Entregue cliente',
          data_hora_entrega_real: agoraIso,
          nfe_entregue_em: p.eh_coleta ? p.nfe_entregue_em : agoraIso,
        }));
        toast.success(
          'Assinatura guardada neste aparelho — será enviada sozinha quando a internet voltar.',
        );
      } else {
        toast.success(
          parada?.eh_coleta
            ? 'Coleta concluída com assinatura.'
            : 'Entrega concluída — NF-e marcada como entregue.',
        );
      }
      navigate('/expedicao/motorista');
    } catch (e) {
      setErro(apiErrorMessage(e));
    } finally {
      setSalvando(false);
    }
  };

  const inputClass =
    'mt-1 w-full min-h-[48px] rounded-[10px] border border-border bg-card px-3 text-[16px]';
  const labelClass = 'block text-[13px] font-semibold text-nexus-ink';

  return (
    <div className="mx-auto w-full max-w-[720px]">
      <Link to="/expedicao/motorista" className="text-[14px] font-semibold text-nexus-orange">
        ← Voltar para a rota
      </Link>
      <h1 className="nexus-heading-xl mt-2">
        {parada?.eh_coleta ? 'Assinatura da coleta' : 'Assinatura da entrega'}
      </h1>
      {parada ? (
        <p className="mt-1.5 text-[15.5px] text-muted-foreground">
          {parada.destino_nome}
          {parada.nfe_saida_numero ? ` · NF-e ${parada.nfe_saida_numero}` : ''}
          {parada.pedido_compra_numero
            ? ` · Pedido de compra ${parada.pedido_compra_numero}`
            : ''}
          {parada.endereco ? ` · ${parada.endereco}` : ''}
        </p>
      ) : null}

      {semInternet ? (
        <p role="status" className="mt-4 flex items-start gap-2 rounded-[12px] border border-amber-300 bg-amber-50 p-3.5 text-[14.5px] font-semibold text-amber-900">
          <WifiOff size={18} className="mt-0.5 shrink-0" />
          <span>
            Sem internet — pode assinar do mesmo jeito. A assinatura fica
            guardada neste aparelho, com a hora de agora, e é enviada
            sozinha quando a internet voltar.
          </span>
        </p>
      ) : null}

      {erro ? (
        <p role="alert" className="mt-4 rounded-[12px] border border-border bg-card p-3.5 text-[14px] text-destructive">
          {erro}
        </p>
      ) : null}

      <div className="nexus-card mt-5 space-y-4 p-4 sm:p-5">
        <label className={labelClass}>
          Nome de quem {parada?.eh_coleta ? 'entregou a mercadoria' : 'recebeu'} *
          <input
            value={nome}
            onChange={(e) => setNome(e.target.value)}
            className={inputClass}
            placeholder="Nome completo"
            autoComplete="off"
          />
        </label>
        <label className={labelClass}>
          Documento (CPF/RG, opcional)
          <input
            value={documento}
            onChange={(e) => setDocumento(e.target.value)}
            className={inputClass}
            inputMode="numeric"
            autoComplete="off"
          />
        </label>

        <div>
          <span className={labelClass}>
            <PenLine size={15} className="mr-1 inline" />
            Assinatura na tela *
          </span>
          <canvas
            ref={canvasRef}
            width={680}
            height={260}
            aria-label="Área de assinatura"
            className="mt-1 w-full touch-none rounded-[12px] border-2 border-dashed border-border bg-white"
            onPointerDown={comecar}
            onPointerMove={mover}
            onPointerUp={() => {
              desenhando.current = false;
            }}
            onPointerLeave={() => {
              desenhando.current = false;
            }}
          />
          <button
            type="button"
            onClick={limpar}
            className="mt-2 inline-flex min-h-[44px] items-center gap-2 rounded-[10px] border border-border bg-card px-3 text-[14px] font-semibold"
          >
            <Eraser size={16} /> Limpar assinatura
          </button>
        </div>

        <label className={labelClass}>
          <Camera size={15} className="mr-1 inline" />
          Foto da entrega/coleta (opcional)
          <input
            type="file"
            accept="image/*"
            capture="environment"
            onChange={(e) => setFoto(e.target.files?.[0] ?? null)}
            className="mt-1 block w-full text-[14px]"
          />
        </label>

        <label className={labelClass}>
          Ou anexe o canhoto assinado em papel (alternativa à assinatura)
          <input
            type="file"
            accept="image/*,.pdf"
            onChange={(e) => setArquivo(e.target.files?.[0] ?? null)}
            className="mt-1 block w-full text-[14px]"
          />
        </label>

        <label className={labelClass}>
          Observação (opcional)
          <textarea
            value={observacao}
            onChange={(e) => setObservacao(e.target.value)}
            rows={2}
            className="mt-1 w-full rounded-[10px] border border-border bg-card px-3 py-2 text-[15px]"
            placeholder="Ex.: entregue sem avaria, 3 volumes conferidos…"
          />
        </label>

        <button
          type="button"
          disabled={salvando}
          onClick={() => void confirmar()}
          className="min-h-[54px] w-full rounded-[12px] bg-nexus-orange text-[16px] font-bold text-white disabled:opacity-50"
        >
          {salvando
            ? 'Registrando…'
            : parada?.eh_coleta
              ? 'Confirmar coleta assinada'
              : 'Confirmar entrega assinada'}
        </button>
        <p className="text-center text-[12.5px] text-muted-foreground">
          Data, hora e localização são registrados junto com a assinatura.
        </p>
      </div>
    </div>
  );
};

export default AssinaturaEntregaPage;
