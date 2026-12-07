import { useState } from 'react';
import { Calculator, Loader2, Plus, RefreshCw } from 'lucide-react';
import { toast } from 'sonner';
import { Badge, NexusButton, NexusCard } from '@/components/nexus';
import { PageHeader } from '@/components/PageHeader';
import { PaginationControls } from '@/components/list/PaginationControls';
import {
  EmpresaRepresentacaoSelect,
  RepresentadaSearchSelect,
} from '@/components/representacao/RepresentacaoEntitySelects';
import { SecaoRecolhivel } from '@/components/representacao/SecaoRecolhivel';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { usePaginatedList } from '@/hooks/usePaginatedList';
import { apiErrorMessage } from '@/services/api/config';
import { parametrosTributariosRepService } from '@/services/api/representacao';
import type { Empresa } from '@/types';
import type {
  EmpresaRepresentada,
  ParametroTributarioRepresentacao,
  RegimeTributarioRep,
  ResultadoSimulacaoTributaria,
} from '@/types/representacao';

function formatCurrency(val?: string | number | null): string {
  const n = Number(val ?? 0);
  if (Number.isNaN(n)) return 'R$ 0,00';
  return n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
}

function toNullableDecimal(raw: string): string | null {
  const clean = raw.trim().replace(',', '.');
  return clean === '' ? null : clean;
}

export default function ParametrosTributariosRepPage() {
  const [empresaSel, setEmpresaSel] = useState<Empresa | null>(null);
  const [representadaSel, setRepresentadaSel] = useState<EmpresaRepresentada | null>(null);
  const [descricao, setDescricao] = useState('');
  const [regime, setRegime] = useState<RegimeTributarioRep>('LUCRO_PRESUMIDO');
  const [vigInicio, setVigInicio] = useState(() => new Date().toISOString().slice(0, 10));
  const [vigFim, setVigFim] = useState('');

  // Classificação & ISS (zero valores hardcoded)
  const [lc116, setLc116] = useState('');
  const [nbs, setNbs] = useState('');
  const [ibge, setIbge] = useState('');
  const [aliqIss, setAliqIss] = useState('');
  const [issRetido, setIssRetido] = useState(false);

  // Tributos federais próprios (Lucro Presumido / configurável)
  const [aliqPis, setAliqPis] = useState('');
  const [aliqCofins, setAliqCofins] = useState('');
  const [presIrpj, setPresIrpj] = useState('');
  const [aliqIrpj, setAliqIrpj] = useState('');
  const [presCsll, setPresCsll] = useState('');
  const [aliqCsll, setAliqCsll] = useState('');

  // Retenções na fonte + mínimos configuráveis
  const [reterIrrf, setReterIrrf] = useState(false);
  const [aliqIrrf, setAliqIrrf] = useState('');
  const [minIrrf, setMinIrrf] = useState('');
  const [reterPcc, setReterPcc] = useState(false);
  const [aliqPisRet, setAliqPisRet] = useState('');
  const [aliqCofinsRet, setAliqCofinsRet] = useState('');
  const [aliqCsllRet, setAliqCsllRet] = useState('');
  const [minPcc, setMinPcc] = useState('');
  const [reterInss, setReterInss] = useState(false);
  const [aliqInss, setAliqInss] = useState('');
  const [minInss, setMinInss] = useState('');

  // Camada preparatória IBS/CBS
  const [habIbsCbs, setHabIbsCbs] = useState(false);
  const [cstIbsCbs, setCstIbsCbs] = useState('');
  const [aliqIbsEst, setAliqIbsEst] = useState('');
  const [aliqIbsMun, setAliqIbsMun] = useState('');
  const [aliqCbs, setAliqCbs] = useState('');

  const [salvando, setSalvando] = useState(false);

  // Simulador tributário
  const [simParamId, setSimParamId] = useState('');
  const [simValor, setSimValor] = useState('');
  const [simDeducoes, setSimDeducoes] = useState('0');
  const [simulando, setSimulando] = useState(false);
  const [simulacao, setSimulacao] = useState<ResultadoSimulacaoTributaria | null>(null);

  const list = usePaginatedList<ParametroTributarioRepresentacao>({
    fetchPage: parametrosTributariosRepService.listPaginated,
    initialPageSize: 15,
  });

  const handleSalvar = async () => {
    if (!empresaSel) {
      toast.error('Selecione a empresa prestadora.');
      return;
    }
    if (!descricao.trim() || !vigInicio) {
      toast.error('Informe descrição e data inicial de vigência.');
      return;
    }
    setSalvando(true);
    try {
      await parametrosTributariosRepService.create({
        empresa: empresaSel.id,
        representada: representadaSel?.id ?? null,
        descricao: descricao.trim(),
        regime_tributario: regime,
        vigencia_inicio: vigInicio,
        vigencia_fim: vigFim || null,
        ativo: true,
        codigo_servico_lc116: lc116.trim(),
        codigo_nbs: nbs.trim(),
        municipio_incidencia_ibge: ibge.trim(),
        aliquota_iss: toNullableDecimal(aliqIss),
        iss_retido_padrao: issRetido,
        aliquota_pis: toNullableDecimal(aliqPis),
        aliquota_cofins: toNullableDecimal(aliqCofins),
        base_presuncao_irpj_percentual: toNullableDecimal(presIrpj),
        aliquota_irpj: toNullableDecimal(aliqIrpj),
        base_presuncao_csll_percentual: toNullableDecimal(presCsll),
        aliquota_csll: toNullableDecimal(aliqCsll),
        reter_irrf: reterIrrf,
        aliquota_irrf: toNullableDecimal(aliqIrrf),
        valor_minimo_retencao_irrf: toNullableDecimal(minIrrf),
        reter_pcc: reterPcc,
        aliquota_pis_retido: toNullableDecimal(aliqPisRet),
        aliquota_cofins_retido: toNullableDecimal(aliqCofinsRet),
        aliquota_csll_retido: toNullableDecimal(aliqCsllRet),
        valor_minimo_retencao_pcc: toNullableDecimal(minPcc),
        reter_inss: reterInss,
        aliquota_inss_retido: toNullableDecimal(aliqInss),
        valor_minimo_retencao_inss: toNullableDecimal(minInss),
        habilitar_ibs_cbs_servicos: habIbsCbs,
        cst_ibs_cbs_servico: cstIbsCbs.trim(),
        aliquota_ibs_estadual: toNullableDecimal(aliqIbsEst),
        aliquota_ibs_municipal: toNullableDecimal(aliqIbsMun),
        aliquota_cbs: toNullableDecimal(aliqCbs),
      });
      toast.success('Parâmetro tributário salvo com validação de vigência.');
      setDescricao('');
      list.reload();
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSalvando(false);
    }
  };

  const handleSimular = async () => {
    if (!simValor || Number(simValor) <= 0) {
      toast.error('Informe um valor de serviços maior que zero para simular.');
      return;
    }
    setSimulando(true);
    try {
      const res = await parametrosTributariosRepService.simular({
        parametro_tributario: simParamId ? Number(simParamId) : null,
        empresa: empresaSel?.id ?? null,
        representada: representadaSel?.id ?? null,
        valor_servicos: simValor,
        valor_deducoes: simDeducoes || '0',
      });
      setSimulacao(res);
    } catch (e) {
      toast.error(apiErrorMessage(e));
    } finally {
      setSimulando(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Parâmetros Tributários da Representação"
        description="Parametrização versionada por vigência para prestação de serviços de representação (ISS, Lucro Presumido, retenções com mínimos configuráveis e camada preparatória IBS/CBS). Totalmente segregada das regras de venda própria."
        actions={
          <NexusButton variant="outline" onClick={() => list.reload()}>
            <RefreshCw className="mr-2 h-4 w-4" />
            Atualizar
          </NexusButton>
        }
      />

      {/* Simulador Tributário */}
      <NexusCard
        title="Simulador Tributário de Serviços"
        subtitle="Valide ISS, retenções federais/INSS com aplicação de limites mínimos e estimativa IBS/CBS antes da emissão da NFS-e."
      >
        <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <div className="space-y-1">
            <Label htmlFor="sim-param">Parâmetro Tributário</Label>
            <select
              id="sim-param"
              className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={simParamId}
              onChange={(e) => setSimParamId(e.target.value)}
            >
              <option value="">Resolver automaticamente por vigência…</option>
              {list.items.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.descricao} ({p.vigencia_inicio})
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1">
            <Label htmlFor="sim-valor">Valor dos Serviços (R$)</Label>
            <Input
              id="sim-valor"
              placeholder="0.00"
              value={simValor}
              onChange={(e) => setSimValor(e.target.value)}
            />
          </div>
          <div className="space-y-1">
            <Label htmlFor="sim-ded">Deduções ISS (R$)</Label>
            <Input
              id="sim-ded"
              value={simDeducoes}
              onChange={(e) => setSimDeducoes(e.target.value)}
            />
          </div>
          <div className="flex items-end">
            <NexusButton onClick={handleSimular} disabled={simulando} className="w-full">
              {simulando ? (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              ) : (
                <Calculator className="mr-2 h-4 w-4" />
              )}
              Simular Tributos
            </NexusButton>
          </div>
        </div>

        {simulacao && (
          <div className="mt-4 rounded-lg border border-primary/30 bg-primary/5 p-4 space-y-2 text-xs">
            <div className="font-semibold text-foreground">
              Parâmetro aplicado: {simulacao.parametro_descricao} ({simulacao.regime_tributario})
            </div>
            <div className="grid grid-cols-2 gap-2 md:grid-cols-6">
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">ISS ({simulacao.aliquota_iss}%)</div>
                <div className="font-semibold">
                  {formatCurrency(simulacao.valor_iss)}{' '}
                  {simulacao.iss_retido ? '(Retido)' : ''}
                </div>
              </div>
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">IRRF Retido</div>
                <div className="font-semibold">{formatCurrency(simulacao.valor_irrf_retido)}</div>
              </div>
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">PCC Retido</div>
                <div className="font-semibold">
                  {formatCurrency(
                    Number(simulacao.valor_pis_retido) +
                      Number(simulacao.valor_cofins_retido) +
                      Number(simulacao.valor_csll_retido),
                  )}
                </div>
              </div>
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">Total Retenções</div>
                <div className="font-semibold text-destructive">
                  {formatCurrency(simulacao.total_retencoes)}
                </div>
              </div>
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">IBS / CBS Est.</div>
                <div className="font-semibold">
                  {formatCurrency(simulacao.valor_ibs_estimado)} /{' '}
                  {formatCurrency(simulacao.valor_cbs_estimado)}
                </div>
              </div>
              <div className="rounded border border-border bg-card p-2">
                <div className="text-muted-foreground">Líquido NFS-e</div>
                <div className="font-bold text-primary">
                  {formatCurrency(simulacao.valor_liquido_nfse)}
                </div>
              </div>
            </div>
          </div>
        )}
      </NexusCard>

      {/* Cadastro de Novo Parâmetro por Vigência */}
      <NexusCard
        title="Novo Parâmetro Tributário por Vigência"
        subtitle="Nenhuma alíquota ou limite mínimo é fixado pelo sistema — informe os parâmetros vigentes conforme orientação contábil."
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1">
              <Label>Empresa Prestadora</Label>
              <EmpresaRepresentacaoSelect
                valueId={empresaSel?.id ?? null}
                selectedEmpresa={empresaSel}
                onSelect={setEmpresaSel}
                onClear={() => setEmpresaSel(null)}
              />
            </div>
            <div className="space-y-1">
              <Label>Representada específica (opcional)</Label>
              <RepresentadaSearchSelect
                valueId={representadaSel?.id ?? null}
                selectedRepresentada={representadaSel}
                onSelect={setRepresentadaSel}
                onClear={() => setRepresentadaSel(null)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="param-desc">Descrição</Label>
              <Input
                id="param-desc"
                placeholder="Ex.: Serviços Representação 2026"
                value={descricao}
                onChange={(e) => setDescricao(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="param-regime">Regime Tributário</Label>
              <select
                id="param-regime"
                className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm"
                value={regime}
                onChange={(e) => setRegime(e.target.value as RegimeTributarioRep)}
              >
                <option value="LUCRO_PRESUMIDO">Lucro Presumido</option>
                <option value="LUCRO_REAL">Lucro Real</option>
                <option value="SIMPLES_NACIONAL">Simples Nacional</option>
                <option value="OUTRO">Outro</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
            <div className="space-y-1">
              <Label htmlFor="vig-ini">Vigência Início</Label>
              <Input
                id="vig-ini"
                type="date"
                value={vigInicio}
                onChange={(e) => setVigInicio(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="vig-fim">Vigência Fim</Label>
              <Input
                id="vig-fim"
                type="date"
                value={vigFim}
                onChange={(e) => setVigFim(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="lc116">Cód. LC 116</Label>
              <Input id="lc116" value={lc116} onChange={(e) => setLc116(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="nbs">NBS</Label>
              <Input id="nbs" value={nbs} onChange={(e) => setNbs(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="ibge">IBGE Incid.</Label>
              <Input id="ibge" value={ibge} onChange={(e) => setIbge(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="aliq-iss">Alíq. ISS (%)</Label>
              <Input id="aliq-iss" value={aliqIss} onChange={(e) => setAliqIss(e.target.value)} />
            </div>
          </div>

          <label className="inline-flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={issRetido}
              onChange={(e) => setIssRetido(e.target.checked)}
            />
            ISS retido na fonte por padrão
          </label>

          <SecaoRecolhivel
            title="Retenções na Fonte (IRRF / PCC / INSS) e Tributos Federais Próprios"
            defaultOpen={false}
          >
            <div className="space-y-3">
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                <div className="rounded-md border border-border p-3 space-y-2">
                  <label className="flex items-center gap-2 text-sm font-medium">
                    <input
                      type="checkbox"
                      checked={reterIrrf}
                      onChange={(e) => setReterIrrf(e.target.checked)}
                    />
                    Reter IRRF
                  </label>
                  <Input
                    placeholder="Alíquota IRRF (%)"
                    value={aliqIrrf}
                    onChange={(e) => setAliqIrrf(e.target.value)}
                  />
                  <Input
                    placeholder="Valor mínimo retenção IRRF (R$)"
                    value={minIrrf}
                    onChange={(e) => setMinIrrf(e.target.value)}
                  />
                </div>

                <div className="rounded-md border border-border p-3 space-y-2">
                  <label className="flex items-center gap-2 text-sm font-medium">
                    <input
                      type="checkbox"
                      checked={reterPcc}
                      onChange={(e) => setReterPcc(e.target.checked)}
                    />
                    Reter PCC (PIS / COFINS / CSLL)
                  </label>
                  <div className="grid grid-cols-3 gap-1.5">
                    <Input
                      placeholder="PIS%"
                      value={aliqPisRet}
                      onChange={(e) => setAliqPisRet(e.target.value)}
                    />
                    <Input
                      placeholder="COF%"
                      value={aliqCofinsRet}
                      onChange={(e) => setAliqCofinsRet(e.target.value)}
                    />
                    <Input
                      placeholder="CSLL%"
                      value={aliqCsllRet}
                      onChange={(e) => setAliqCsllRet(e.target.value)}
                    />
                  </div>
                  <Input
                    placeholder="Valor mínimo retenção PCC (R$)"
                    value={minPcc}
                    onChange={(e) => setMinPcc(e.target.value)}
                  />
                </div>

                <div className="rounded-md border border-border p-3 space-y-2">
                  <label className="flex items-center gap-2 text-sm font-medium">
                    <input
                      type="checkbox"
                      checked={reterInss}
                      onChange={(e) => setReterInss(e.target.checked)}
                    />
                    Reter INSS
                  </label>
                  <Input
                    placeholder="Alíquota INSS (%)"
                    value={aliqInss}
                    onChange={(e) => setAliqInss(e.target.value)}
                  />
                  <Input
                    placeholder="Valor mínimo retenção INSS (R$)"
                    value={minInss}
                    onChange={(e) => setMinInss(e.target.value)}
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2 md:grid-cols-6">
                <Input placeholder="PIS próprio %" value={aliqPis} onChange={(e) => setAliqPis(e.target.value)} />
                <Input placeholder="COFINS próprio %" value={aliqCofins} onChange={(e) => setAliqCofins(e.target.value)} />
                <Input placeholder="Presunção IRPJ %" value={presIrpj} onChange={(e) => setPresIrpj(e.target.value)} />
                <Input placeholder="Alíq. IRPJ %" value={aliqIrpj} onChange={(e) => setAliqIrpj(e.target.value)} />
                <Input placeholder="Presunção CSLL %" value={presCsll} onChange={(e) => setPresCsll(e.target.value)} />
                <Input placeholder="Alíq. CSLL %" value={aliqCsll} onChange={(e) => setAliqCsll(e.target.value)} />
              </div>
            </div>
          </SecaoRecolhivel>

          <SecaoRecolhivel
            title="Camada Preparatória Reforma Tributária — IBS / CBS para Serviços"
            defaultOpen={false}
          >
            <div className="space-y-3">
              <label className="inline-flex items-center gap-2 text-sm font-medium">
                <input
                  type="checkbox"
                  checked={habIbsCbs}
                  onChange={(e) => setHabIbsCbs(e.target.checked)}
                />
                Habilitar estimativa preparatória IBS/CBS para serviços
              </label>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                <Input placeholder="CST IBS/CBS" value={cstIbsCbs} onChange={(e) => setCstIbsCbs(e.target.value)} />
                <Input placeholder="Alíq. IBS Estadual %" value={aliqIbsEst} onChange={(e) => setAliqIbsEst(e.target.value)} />
                <Input placeholder="Alíq. IBS Municipal %" value={aliqIbsMun} onChange={(e) => setAliqIbsMun(e.target.value)} />
                <Input placeholder="Alíq. CBS %" value={aliqCbs} onChange={(e) => setAliqCbs(e.target.value)} />
              </div>
            </div>
          </SecaoRecolhivel>

          <NexusButton onClick={handleSalvar} disabled={salvando}>
            {salvando ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Plus className="mr-2 h-4 w-4" />
            )}
            Salvar Parâmetro Tributário
          </NexusButton>
        </div>
      </NexusCard>

      {/* Tabela de Parâmetros Cadastrados */}
      <NexusCard title="Parâmetros Tributários Vigentes e Históricos">
        {list.loading ? (
          <div className="py-6 text-sm text-muted-foreground">Carregando parâmetros…</div>
        ) : list.items.length === 0 ? (
          <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
            Nenhum parâmetro tributário cadastrado ainda.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs uppercase text-muted-foreground">
                  <th className="py-2 pr-3">Descrição / Escopo</th>
                  <th className="py-2 pr-3">Vigência</th>
                  <th className="py-2 pr-3">LC 116 / ISS</th>
                  <th className="py-2 pr-3">Retenções</th>
                  <th className="py-2">IBS / CBS</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {list.items.map((p) => (
                  <tr key={p.id}>
                    <td className="py-2.5 pr-3">
                      <div className="font-medium">{p.descricao}</div>
                      <div className="text-xs text-muted-foreground">
                        {p.empresa_nome} · {p.representada_nome || 'Geral'} · {p.regime_tributario_label}
                      </div>
                    </td>
                    <td className="py-2.5 pr-3 text-xs">
                      {p.vigencia_inicio} até {p.vigencia_fim || 'em aberto'}
                    </td>
                    <td className="py-2.5 pr-3 text-xs">
                      {p.codigo_servico_lc116 || '—'} · {p.aliquota_iss ?? '0'}%
                    </td>
                    <td className="py-2.5 pr-3">
                      <div className="flex flex-wrap gap-1">
                        {p.reter_irrf && <Badge variant="info">IRRF {p.aliquota_irrf}%</Badge>}
                        {p.reter_pcc && <Badge variant="info">PCC</Badge>}
                        {p.reter_inss && <Badge variant="info">INSS {p.aliquota_inss_retido}%</Badge>}
                        {!p.reter_irrf && !p.reter_pcc && !p.reter_inss && (
                          <span className="text-xs text-muted-foreground">Sem retenções</span>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 text-xs">
                      {p.habilitar_ibs_cbs_servicos ? (
                        <Badge variant="success">Habilitado</Badge>
                      ) : (
                        <Badge variant="neutral">Inativo</Badge>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="mt-4">
          <PaginationControls
            page={list.page}
            pageSize={list.pageSize}
            count={list.count}
            totalPages={list.totalPages}
            onPageChange={list.setPage}
            onPageSizeChange={list.setPageSize}
          />
        </div>
      </NexusCard>
    </div>
  );
}
