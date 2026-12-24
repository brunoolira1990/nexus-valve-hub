import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Download, Printer } from 'lucide-react';
import { toast } from 'sonner';
import { NexusButton } from '@/components/nexus';
import { PageHeader } from '@/components/PageHeader';
import { downloadBlobFile } from '@/lib/downloadBlobFile';
import { apiErrorMessage } from '@/services/api/config';
import { contratosRepresentacaoService } from '@/services/api/representacao';
import type { ContratoTermosJuridicos } from '@/types/representacao';

/**
 * Termos jurídicos do contrato de representação (Lei 4.886/65),
 * gerados a partir dos dados cadastrados. Página dedicada, pronta
 * para baixar em PDF, imprimir e assinar (print CSS esconde a
 * navegação).
 */
export default function ContratoTermosJuridicosPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [termos, setTermos] = useState<ContratoTermosJuridicos | null>(null);
  const [loading, setLoading] = useState(true);
  const [baixandoPdf, setBaixandoPdf] = useState(false);

  useEffect(() => {
    if (!id) return;
    contratosRepresentacaoService
      .termosJuridicos(Number(id))
      .then(setTermos)
      .catch((e) => toast.error(apiErrorMessage(e)))
      .finally(() => setLoading(false));
  }, [id]);

  const handleBaixarPdf = async () => {
    if (!id || !termos) return;
    setBaixandoPdf(true);
    try {
      const blob = await contratosRepresentacaoService.termosJuridicosPdf(Number(id));
      downloadBlobFile(blob, `contrato-${termos.numero}-termos-juridicos.pdf`);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setBaixandoPdf(false);
    }
  };

  return (
    <div className="space-y-4">
      <style>{`
        @media print {
          .no-print { display: none !important; }
          .termos-doc { box-shadow: none !important; border: none !important; }
          body { background: #fff !important; }
        }
      `}</style>
      <div className="no-print">
        <PageHeader
          title="Termos Jurídicos do Contrato"
          description="Modelo de contrato de representação comercial (Lei nº 4.886/65) preenchido com os dados cadastrados, pronto para baixar em PDF, imprimir e assinar."
          actions={
            <div className="flex flex-wrap gap-2">
              <NexusButton
                variant="outline"
                onClick={() => navigate(`/representacao/contratos/${id}`)}
              >
                <ArrowLeft className="mr-2 h-4 w-4" />
                Voltar ao contrato
              </NexusButton>
              <NexusButton
                variant="outline"
                onClick={() => window.print()}
                disabled={!termos}
              >
                <Printer className="mr-2 h-4 w-4" />
                Imprimir
              </NexusButton>
              <NexusButton
                onClick={() => void handleBaixarPdf()}
                disabled={!termos || baixandoPdf}
              >
                <Download className="mr-2 h-4 w-4" />
                {baixandoPdf ? 'Gerando PDF…' : 'Baixar PDF'}
              </NexusButton>
            </div>
          }
        />
      </div>

      {loading ? (
        <p className="text-sm text-muted-foreground">Gerando termos jurídicos…</p>
      ) : termos ? (
        <article className="termos-doc mx-auto max-w-3xl rounded-xl border border-border bg-white p-8 text-black shadow-sm sm:p-12">
          <h1 className="mb-4 text-center font-serif text-lg font-bold uppercase leading-snug">
            {termos.titulo}
          </h1>
          <p className="no-print mb-6 rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            {termos.aviso}
          </p>
          {termos.clausulas.map((clausula) => (
            <section key={clausula.titulo} className="mb-5">
              <h2 className="mb-1 font-serif text-base font-bold">{clausula.titulo}</h2>
              <p className="text-justify font-serif text-[15px] leading-relaxed">
                {clausula.texto}
              </p>
            </section>
          ))}
          <pre className="mt-8 whitespace-pre-wrap font-serif text-[15px] leading-relaxed">
            {termos.assinatura}
          </pre>
        </article>
      ) : (
        <p className="text-sm text-muted-foreground">
          Não foi possível gerar os termos jurídicos deste contrato.
        </p>
      )}
    </div>
  );
}
