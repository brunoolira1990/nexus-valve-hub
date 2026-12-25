import { Fragment, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Calculator, ChevronDown, ChevronRight, Download, Landmark, Lock, Receipt } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { DataTable, DataTableShell } from '@/components/nexus/DataTable';
import { CadastroIdentidade, CadastroKpi } from '@/components/cadastros/CadastroResumo';
import { InlineConfirmationSection, type InlineConfirmation } from '@/components/pattern/InlineConfirmationSection';
import { EmptyState, ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { rhService } from '@/services/api/rh';
import {
  BannerAviso,
  BannerErro,
  BannerSucesso,
  competenciaRotulo,
  dataBr,
  mensagemErro,
  moeda,
  numero,
  rotulo,
  useDados,
} from './rhShared';

type Acao = 'calcular' | 'fechar' | 'gerar-titulos' | 'gerar-lancamentos';

const TEXTOS_ACAO: Record<Acao, { titulo: string; mensagem: string; confirmar: string }> = {
  calcular: {
    titulo: 'Calcular a folha?',
    mensagem: 'Os holerites são (re)gerados para os vínculos ativos usando salário, ponto, benefícios e as tabelas legais vigentes. Holerites anteriores desta folha são substituídos.',
    confirmar: 'Calcular agora',
  },
  fechar: {
    titulo: 'Fechar a folha?',
    mensagem: 'Depois de fechada, a folha não recalcula. Confira os holerites antes: o fechamento oficial e as guias continuam com o contador.',
    confirmar: 'Fechar folha',
  },
  'gerar-titulos': {
    titulo: 'Gerar títulos no Financeiro?',
    mensagem: 'Cria os títulos a pagar do líquido dos colaboradores e das guias (INSS/IRRF/FGTS) no Financeiro, com vencimento na data de pagamento.',
    confirmar: 'Gerar títulos',
  },
  'gerar-lancamentos': {
    titulo: 'Gerar lançamentos contábeis?',
    mensagem: 'Cria os lançamentos da folha (salários, encargos e provisões) no módulo Contábil para conferência do contador.',
    confirmar: 'Gerar lançamentos',
  },
};

/** Detalhe da folha: totais, holerites expansíveis por linha (itens),
 * ações com confirmação em seção da página (sem modal) e PDF por holerite. */
export default function RhFolhaDetalhePage() {
  const { id } = useParams();
  const folhaId = Number(id);
  const navigate = useNavigate();
  const [expandido, setExpandido] = useState<number | null>(null);
  const [confirmacao, setConfirmacao] = useState<InlineConfirmation | null>(null);
  const [executando, setExecutando] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [erroAcao, setErroAcao] = useState<string | null>(null);

  const folha = useDados(() => rhService.obterFolha(folhaId), [folhaId]);
  const holerites = useDados(() => rhService.holeritesDaFolha(folhaId).catch(() => []), [folhaId]);

  const f = folha.dados;
  const fechada = f?.status === 'FECHADA';

  const executar = async (acao: Acao) => {
    setExecutando(true);
    setConfirmacao((atual) => (atual ? { ...atual, loading: true } : atual));
    setErroAcao(null);
    setAviso(null);
    try {
      const resultado = await rhService.acaoFolha(folhaId, acao);
      const criados = resultado?.criados;
      setAviso(
        resultado?.detail ||
          (acao === 'calcular'
            ? 'Folha calculada. Confira os holerites abaixo.'
            : acao === 'fechar'
              ? 'Folha fechada.'
              : acao === 'gerar-titulos'
                ? `Títulos gerados no Financeiro${criados !== undefined ? `: ${criados}` : ''}.`
                : `Lançamentos gerados no Contábil${criados !== undefined ? `: ${criados}` : ''}.`),
      );
      setConfirmacao(null);
      await Promise.all([folha.recarregar(), holerites.recarregar()]);
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível concluir a ação na folha.'));
      setConfirmacao(null);
    } finally {
      setExecutando(false);
    }
  };

  const pedirConfirmacao = (acao: Acao) => {
    const texto = TEXTOS_ACAO[acao];
    setConfirmacao({
      title: texto.titulo,
      message: texto.mensagem,
      confirmLabel: texto.confirmar,
      destructive: acao === 'fechar',
      loading: executando,
      onConfirm: () => void executar(acao),
    });
  };

  const baixarPdf = async (holeriteId: number, nome: string) => {
    setErroAcao(null);
    try {
      await rhService.baixarHoleritePdf(holeriteId, `holerite-${nome.replace(/\s+/g, '-').toLowerCase()}.pdf`);
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível baixar o PDF do holerite.'));
    }
  };

  if (folha.carregando && !f) return <LoadingState variant="page" message="Carregando folha…" />;
  if (folha.erro && !f) return <ErrorState message={folha.erro} onRetry={() => void folha.recarregar()} />;
  if (!f) return null;

  return (
    <div>
      <button type="button" className="nexus-back-btn" onClick={() => navigate('/rh/folhas')}>
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Voltar para folhas
      </button>
      <PageHeader
        title={`Folha ${rotulo(f.tipo).toLowerCase()} · ${competenciaRotulo(f.competencia_ano, f.competencia_mes)}`}
        description={[
          f.empresa_nome,
          f.data_pagamento ? `pagamento em ${dataBr(f.data_pagamento)}` : null,
        ]
          .filter(Boolean)
          .join(' · ')}
        actions={<StatusBadge status={f.status} label={rotulo(f.status)} className="self-center" />}
      />

      <BannerSucesso mensagem={aviso} />
      <BannerErro mensagem={erroAcao} />
      {fechada ? (
        <BannerAviso>
          Folha {rotulo(f.status).toLowerCase()}: não recalcula mais. Correções entram como folha complementar.
        </BannerAviso>
      ) : null}

      <div className="mb-3.5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <CadastroKpi rotulo="Líquido a pagar" valor={moeda(f.total_liquido)} detalhe={`${holerites.dados?.length ?? 0} holerite(s)`} />
        <CadastroKpi
          rotulo="Proventos / descontos"
          valor={moeda(f.total_proventos)}
          detalhe={`descontos de ${moeda(f.total_descontos)}`}
        />
        <CadastroKpi
          rotulo="Encargos e guias"
          valor={moeda(numero(f.total_inss) + numero(f.total_irrf) + numero(f.total_fgts))}
          detalhe={`INSS ${moeda(f.total_inss)} · IRRF ${moeda(f.total_irrf)} · FGTS ${moeda(f.total_fgts)}`}
        />
        <CadastroKpi rotulo="Custo total da folha" valor={moeda(f.custo_total)} detalhe={`encargos patronais ${moeda(f.total_encargos_patronais)}`} />
      </div>

      <div className="mb-3.5 flex flex-wrap gap-2">
        <NexusButton type="button" variant="primary" disabled={fechada || executando} onClick={() => pedirConfirmacao('calcular')}>
          <Calculator className="h-4 w-4" aria-hidden />
          Calcular
        </NexusButton>
        <NexusButton type="button" variant="outline" disabled={fechada || executando} onClick={() => pedirConfirmacao('fechar')}>
          <Lock className="h-4 w-4" aria-hidden />
          Fechar folha
        </NexusButton>
        <NexusButton type="button" variant="outline" disabled={executando} onClick={() => pedirConfirmacao('gerar-titulos')}>
          <Receipt className="h-4 w-4" aria-hidden />
          Gerar títulos
        </NexusButton>
        <NexusButton type="button" variant="outline" disabled={executando} onClick={() => pedirConfirmacao('gerar-lancamentos')}>
          <Landmark className="h-4 w-4" aria-hidden />
          Gerar lançamentos
        </NexusButton>
      </div>

      <div className="mb-3.5">
        <InlineConfirmationSection confirmation={confirmacao} onCancel={() => setConfirmacao(null)} />
      </div>

      <DataTableShell>
        {holerites.carregando && !holerites.dados ? (
          <LoadingState variant="table" message="Carregando holerites…" />
        ) : !holerites.dados?.length ? (
          <EmptyState
            title="Nenhum holerite nesta folha ainda."
            message="Clique em Calcular para gerar os holerites dos vínculos ativos da competência."
            actionLabel={fechada ? undefined : 'Calcular agora'}
            onAction={fechada ? undefined : () => pedirConfirmacao('calcular')}
          />
        ) : (
          <DataTable mobileMode="cards">
            <thead>
              <tr>
                <th className="w-10" aria-label="Expandir" />
                <th>Colaborador</th>
                <th className="text-right">Salário base</th>
                <th className="text-right">Proventos</th>
                <th className="text-right">Descontos</th>
                <th className="text-right">Líquido</th>
                <th className="w-16">PDF</th>
              </tr>
            </thead>
            <tbody>
              {holerites.dados.map((holerite) => {
                const aberto = expandido === holerite.id;
                return (
                  <Fragment key={holerite.id}>
                    <tr
                      className="cursor-pointer"
                      title={aberto ? 'Fechar itens' : 'Ver itens do holerite'}
                      onClick={() => setExpandido(aberto ? null : holerite.id)}
                    >
                      <td>
                        {aberto ? (
                          <ChevronDown className="h-4 w-4 text-muted-foreground" aria-hidden />
                        ) : (
                          <ChevronRight className="h-4 w-4 text-muted-foreground" aria-hidden />
                        )}
                      </td>
                      <td>
                        <CadastroIdentidade
                          nome={holerite.vinculo_nome}
                          detalhe={[holerite.cargo, holerite.departamento].filter(Boolean).join(' · ') || null}
                        />
                      </td>
                      <td className="whitespace-nowrap text-right tabular-nums">{moeda(holerite.salario_base)}</td>
                      <td className="whitespace-nowrap text-right tabular-nums">{moeda(holerite.total_proventos)}</td>
                      <td className="whitespace-nowrap text-right tabular-nums">{moeda(holerite.total_descontos)}</td>
                      <td className="whitespace-nowrap text-right font-semibold tabular-nums">{moeda(holerite.liquido)}</td>
                      <td>
                        <div onClick={(e) => e.stopPropagation()}>
                          <NexusButton
                            type="button"
                            variant="ghost"
                            size="icon"
                            className="h-9 w-9"
                            aria-label={`Baixar PDF do holerite de ${holerite.vinculo_nome}`}
                            title="Baixar holerite em PDF"
                            onClick={() => void baixarPdf(holerite.id, holerite.vinculo_nome)}
                          >
                            <Download className="h-4 w-4" aria-hidden />
                          </NexusButton>
                        </div>
                      </td>
                    </tr>
                    {aberto ? (
                      <tr>
                        <td colSpan={7} className="bg-muted/30">
                          <div className="grid gap-4 p-2 lg:grid-cols-[1fr_260px]">
                            <table className="w-full text-sm">
                              <thead>
                                <tr className="text-left text-[11px] uppercase tracking-wide text-muted-foreground">
                                  <th className="py-1 pr-3">Rubrica</th>
                                  <th className="py-1 pr-3">Descrição</th>
                                  <th className="py-1 pr-3 text-right">Referência</th>
                                  <th className="py-1 text-right">Valor</th>
                                </tr>
                              </thead>
                              <tbody>
                                {(holerite.itens || []).map((item, idx) => (
                                  <tr key={`${item.rubrica_codigo}-${idx}`} className="border-t border-border/60">
                                    <td className="py-1.5 pr-3 tabular-nums text-muted-foreground">{item.rubrica_codigo}</td>
                                    <td className="py-1.5 pr-3">
                                      {item.descricao}
                                      <span className="ml-2 text-xs text-muted-foreground">{rotulo(item.tipo)}</span>
                                    </td>
                                    <td className="py-1.5 pr-3 text-right tabular-nums">
                                      {item.referencia !== null && item.referencia !== undefined && item.referencia !== ''
                                        ? numero(item.referencia).toLocaleString('pt-BR')
                                        : '—'}
                                    </td>
                                    <td
                                      className={`py-1.5 text-right font-medium tabular-nums ${
                                        item.tipo === 'DESCONTO' ? 'text-destructive' : 'text-nexus-petrol'
                                      }`}
                                    >
                                      {item.tipo === 'DESCONTO' ? '− ' : ''}
                                      {moeda(item.valor)}
                                    </td>
                                  </tr>
                                ))}
                                {!holerite.itens?.length ? (
                                  <tr>
                                    <td colSpan={4} className="py-2 text-muted-foreground">
                                      Sem itens detalhados neste holerite.
                                    </td>
                                  </tr>
                                ) : null}
                              </tbody>
                            </table>
                            <dl className="space-y-1.5 text-sm">
                              <div className="flex justify-between"><dt className="text-muted-foreground">INSS</dt><dd className="tabular-nums">{moeda(holerite.inss)}</dd></div>
                              <div className="flex justify-between"><dt className="text-muted-foreground">IRRF</dt><dd className="tabular-nums">{moeda(holerite.irrf)}</dd></div>
                              <div className="flex justify-between"><dt className="text-muted-foreground">FGTS (depósito)</dt><dd className="tabular-nums">{moeda(holerite.fgts)}</dd></div>
                              <div className="flex justify-between"><dt className="text-muted-foreground">Encargos patronais</dt><dd className="tabular-nums">{moeda(holerite.encargos_patronais)}</dd></div>
                              <div className="flex justify-between border-t border-border pt-1.5 font-semibold text-nexus-petrol">
                                <dt>Líquido</dt><dd className="tabular-nums">{moeda(holerite.liquido)}</dd>
                              </div>
                            </dl>
                          </div>
                        </td>
                      </tr>
                    ) : null}
                  </Fragment>
                );
              })}
            </tbody>
          </DataTable>
        )}
      </DataTableShell>
    </div>
  );
}
