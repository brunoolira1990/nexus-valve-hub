import { useState } from 'react';
import { Download } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { NexusButton } from '@/components/nexus';
import { EmptyState, ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { rhService } from '@/services/api/rh';
import { BannerErro, competenciaTexto, mensagemErro, moeda, rotulo, useDados } from './rhShared';

/** Meus holerites: visão do colaborador logado, com download em PDF. */
export default function RhMeusHoleritesPage() {
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const { dados, carregando, erro, recarregar } = useDados(() => rhService.meusHolerites(), []);

  const baixar = async (id: number, competencia: string) => {
    setErroAcao(null);
    try {
      await rhService.baixarHoleritePdf(id, `meu-holerite-${competencia}.pdf`);
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível baixar o PDF do holerite.'));
    }
  };

  return (
    <div>
      <PageHeader
        title="Meus holerites"
        description="Seus demonstrativos de pagamento por competência, com PDF para baixar."
      />
      <BannerErro mensagem={erroAcao} />
      <DataTableShell>
        {carregando && !dados ? (
          <LoadingState variant="table" message="Carregando seus holerites…" />
        ) : erro && !dados ? (
          <div className="p-5">
            <ErrorState message={erro} onRetry={() => void recarregar()} />
          </div>
        ) : !dados?.itens.length ? (
          <EmptyState
            title="Nenhum holerite disponível."
            message={
              dados?.detail ||
              'Quando a folha da competência for calculada e fechada, seu holerite aparece aqui.'
            }
          />
        ) : (
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th>Competência</th>
                <th>Tipo de folha</th>
                <th className="text-right">Proventos</th>
                <th className="text-right">Descontos</th>
                <th className="text-right">Líquido recebido</th>
                <th className="w-32">Documento</th>
              </tr>
            </thead>
            <tbody>
              {dados.itens.map((holerite) => (
                <tr key={holerite.id}>
                  <td className="whitespace-nowrap font-semibold text-nexus-petrol">
                    {competenciaTexto(holerite.competencia)}
                  </td>
                  <td className="whitespace-nowrap">{rotulo(holerite.tipo_folha)}</td>
                  <td className="whitespace-nowrap text-right tabular-nums">{moeda(holerite.total_proventos)}</td>
                  <td className="whitespace-nowrap text-right tabular-nums">{moeda(holerite.total_descontos)}</td>
                  <td className="whitespace-nowrap text-right font-semibold tabular-nums">{moeda(holerite.liquido)}</td>
                  <td>
                    <NexusButton
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => void baixar(holerite.id, holerite.competencia)}
                    >
                      <Download className="h-4 w-4" aria-hidden />
                      PDF
                    </NexusButton>
                  </td>
                </tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </DataTableShell>
    </div>
  );
}
