import { forwardRef, useCallback, useEffect, useImperativeHandle, useMemo, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { apiErrorMessage } from '@/services/api/config';
import { etiquetaRosca } from '@/lib/roscaLabel';
import {
  requisitosMedidasPermitidasModal,
  tipoMedidaPrincipalPorDimensional,
  tipoMedidaSecundariaPorDimensional,
} from '@/lib/familiaRegra';
import {
  familiaVariacoesService,
  polegadasService,
  roscasConexaoService,
  schedulesEspessuraService,
  type FamiliaPolegadaPermitidaRow,
  type FamiliaRoscaPermitidaRow,
  type FamiliaSchedulePermitidoRow,
} from '@/services/api/produtos';
import type {
  Polegada,
  RoscaConexao,
  ScheduleEspessura,
  TipoDimensional,
  TipoRegraCodigo,
} from '@/types';

type TipoPolegadaPermitida = 'principal' | 'secundaria' | 'ambas';

const OPCOES_TIPO_POLEGADA: { value: TipoPolegadaPermitida; label: string }[] = [
  { value: 'principal', label: 'Principal' },
  { value: 'secundaria', label: 'Secundária' },
  { value: 'ambas', label: 'Ambas' },
];

const SEM_FILTRO = '';

export type FamiliaDominioResumo = {
  carregado: boolean;
  salvando: boolean;
  roscas: number;
  schedules: number;
  polegadas: number;
};

/**
 * A gravação do domínio perdeu o botão próprio: o cabeçalho da tela é o único "Salvar"
 * e é ele que chama `salvarDominio()` depois de gravar a família.
 */
export type FamiliaDominioHandle = {
  salvarDominio: () => Promise<boolean>;
};

interface FamiliaDominioCardProps {
  familiaId: number;
  tipoRegraCodigo?: TipoRegraCodigo;
  tipoDimensional?: TipoDimensional;
  dominioRef?: React.Ref<FamiliaDominioHandle>;
  onResumoChange?: (resumo: FamiliaDominioResumo) => void;
  onErroChange?: (erro: string | null) => void;
}

function tiposMedidaCompativeisComDimensional(td?: TipoDimensional): Array<'NPS' | 'OD'> {
  if (!td) return [];
  if (td === 'CANTONEIRA_POLEGADA') return ['OD'];
  const set = new Set<'NPS' | 'OD'>();
  const p1 = tipoMedidaPrincipalPorDimensional(td);
  const p2 = tipoMedidaSecundariaPorDimensional(td);
  if (p1) set.add(p1);
  if (p2) set.add(p2);
  return Array.from(set);
}

function FamiliaDominioCardConteudo({
  familiaId,
  tipoRegraCodigo,
  tipoDimensional,
  dominioRef,
  onResumoChange,
  onErroChange,
}: FamiliaDominioCardProps) {
  const [roscas, setRoscas] = useState<RoscaConexao[]>([]);
  const [schedules, setSchedules] = useState<ScheduleEspessura[]>([]);
  const [polegadas, setPolegadas] = useState<Polegada[]>([]);
  const [rowsRosca, setRowsRosca] = useState<FamiliaRoscaPermitidaRow[]>([]);
  const [rowsSchedule, setRowsSchedule] = useState<FamiliaSchedulePermitidoRow[]>([]);
  const [rowsPolegada, setRowsPolegada] = useState<FamiliaPolegadaPermitidaRow[]>([]);

  const [roscaIds, setRoscaIds] = useState<number[]>([]);
  const [scheduleIds, setScheduleIds] = useState<number[]>([]);
  const [polegadaTipos, setPolegadaTipos] = useState<Record<number, TipoPolegadaPermitida>>({});
  const [roscaPadrao, setRoscaPadrao] = useState<number | null>(null);
  const [schedulePadrao, setSchedulePadrao] = useState<number | null>(null);
  const [filtroPolegada, setFiltroPolegada] = useState(SEM_FILTRO);
  const [mostrarTodasPolegadas, setMostrarTodasPolegadas] = useState(false);

  const [carregandoCatalogo, setCarregandoCatalogo] = useState(true);
  const [carregandoDominio, setCarregandoDominio] = useState(true);
  const [salvando, setSalvando] = useState(false);

  const flagsRegra = useMemo(() => {
    if (!tipoRegraCodigo && !tipoDimensional) {
      return {
        usa_rosca_conexao: true,
        usa_schedule: true,
        usa_polegada_principal: true,
        usa_polegada_secundaria: true,
      };
    }
    return requisitosMedidasPermitidasModal(tipoDimensional, tipoRegraCodigo);
  }, [tipoDimensional, tipoRegraCodigo]);

  const mostrarRoscas = flagsRegra.usa_rosca_conexao;
  const mostrarSchedules = flagsRegra.usa_schedule;
  const mostrarPolegadas = flagsRegra.usa_polegada_principal || flagsRegra.usa_polegada_secundaria;
  const tiposMedidaCompativeis = useMemo(
    () => tiposMedidaCompativeisComDimensional(tipoDimensional),
    [tipoDimensional],
  );

  // O erro do domínio sobe no alerta único da tela — sem uma segunda caixa na página.
  const reportarErro = useCallback(
    (mensagem: string | null) => onErroChange?.(mensagem),
    [onErroChange],
  );

  useEffect(() => {
    let ativo = true;
    void Promise.all([
      roscasConexaoService.getAll(),
      schedulesEspessuraService.getAll(),
      polegadasService.getAll(),
    ])
      .then(([r, s, p]) => {
        if (!ativo) return;
        setRoscas(r);
        setSchedules(s);
        setPolegadas(p);
      })
      .catch(() => {
        if (ativo) reportarErro('Não foi possível carregar os catálogos de rosca, schedule e polegada.');
      })
      .finally(() => {
        if (ativo) setCarregandoCatalogo(false);
      });
    return () => {
      ativo = false;
    };
  }, [reportarErro]);

  const recarregarDominio = useCallback(async () => {
    setCarregandoDominio(true);
    try {
      const [rr, sr, pr] = await Promise.all([
        familiaVariacoesService.listRoscasPermitidas(familiaId),
        familiaVariacoesService.listSchedulesPermitidos(familiaId),
        familiaVariacoesService.listPolegadasPermitidas(familiaId),
      ]);
      setRowsRosca(rr);
      setRowsSchedule(sr);
      setRowsPolegada(pr);

      const roscasAtivas = rr.filter((x) => x.ativo);
      setRoscaIds(roscasAtivas.map((x) => x.rosca_conexao));
      setRoscaPadrao(roscasAtivas.find((x) => x.padrao_da_familia)?.rosca_conexao ?? null);

      const schedulesAtivos = sr.filter((x) => x.ativo);
      setScheduleIds(schedulesAtivos.map((x) => x.schedule));
      setSchedulePadrao(schedulesAtivos.find((x) => x.padrao_da_familia)?.schedule ?? null);

      const tipos: Record<number, TipoPolegadaPermitida> = {};
      pr.filter((x) => x.ativo).forEach((x) => {
        tipos[x.polegada] = x.tipo;
      });
      setPolegadaTipos(tipos);
    } catch (e) {
      reportarErro(apiErrorMessage(e, { fallback: 'Não foi possível carregar o domínio desta família.' }));
    } finally {
      setCarregandoDominio(false);
    }
  }, [familiaId, reportarErro]);

  useEffect(() => {
    void recarregarDominio();
  }, [recarregarDominio]);

  const toggleRosca = (id: number, marcado: boolean) => {
    setRoscaIds((prev) => (marcado ? [...new Set([...prev, id])] : prev.filter((x) => x !== id)));
    if (!marcado) setRoscaPadrao((prev) => (prev === id ? null : prev));
  };

  const toggleSchedule = (id: number, marcado: boolean) => {
    setScheduleIds((prev) => (marcado ? [...new Set([...prev, id])] : prev.filter((x) => x !== id)));
    if (!marcado) setSchedulePadrao((prev) => (prev === id ? null : prev));
  };

  const togglePolegada = (id: number, marcado: boolean) => {
    setPolegadaTipos((prev) => {
      const next = { ...prev };
      if (marcado) next[id] = 'ambas';
      else delete next[id];
      return next;
    });
  };

  const polegadasVisiveis = useMemo(() => {
    const termo = filtroPolegada.trim().toUpperCase();
    return polegadas.filter((p) => {
      const jaMarcada = polegadaTipos[p.id] !== undefined;
      if (
        !mostrarTodasPolegadas &&
        tiposMedidaCompativeis.length > 0 &&
        !jaMarcada &&
        p.tipo_medida &&
        !tiposMedidaCompativeis.includes(p.tipo_medida as 'NPS' | 'OD')
      ) {
        return false;
      }
      if (!termo) return true;
      return (
        (p.codigo || '').toUpperCase().includes(termo) ||
        (p.codigo_oficial || '').toUpperCase().includes(termo) ||
        (p.descricao || '').toUpperCase().includes(termo)
      );
    });
  }, [polegadas, filtroPolegada, mostrarTodasPolegadas, tiposMedidaCompativeis, polegadaTipos]);

  useEffect(() => {
    onResumoChange?.({
      carregado: !carregandoDominio,
      salvando,
      roscas: roscaIds.length,
      schedules: scheduleIds.length,
      polegadas: Object.keys(polegadaTipos).length,
    });
  }, [onResumoChange, carregandoDominio, salvando, roscaIds.length, scheduleIds.length, polegadaTipos]);

  const salvar = useCallback(async (): Promise<boolean> => {
    reportarErro(null);
    setSalvando(true);
    try {
      // 1) Solta o padrão antigo antes de reativar/criar/marcar outro (constraint de padrão único).
      for (const row of rowsRosca) {
        if (row.padrao_da_familia && row.rosca_conexao !== roscaPadrao) {
          await familiaVariacoesService.patchRoscaPermitida(row.id, { padrao_da_familia: false });
        }
      }
      for (const row of rowsSchedule) {
        if (row.padrao_da_familia && row.schedule !== schedulePadrao) {
          await familiaVariacoesService.patchSchedulePermitido(row.id, { padrao_da_familia: false });
        }
      }

      // 2) Remove o que deixou de ser selecionado (polegada: antes de criar/reativar outro tipo).
      const roscaDesejada = new Set(roscaIds);
      for (const row of rowsRosca) {
        if (!roscaDesejada.has(row.rosca_conexao)) {
          await familiaVariacoesService.removeRoscaPermitida(row.id);
        }
      }
      const scheduleDesejado = new Set(scheduleIds);
      for (const row of rowsSchedule) {
        if (!scheduleDesejado.has(row.schedule)) {
          await familiaVariacoesService.removeSchedulePermitido(row.id);
        }
      }
      const chavesPolegada = new Set(
        Object.entries(polegadaTipos).map(([polegadaId, tipo]) => `${polegadaId}:${tipo}`),
      );
      for (const row of rowsPolegada) {
        if (!chavesPolegada.has(`${row.polegada}:${row.tipo}`)) {
          await familiaVariacoesService.removePolegadaPermitida(row.id);
        }
      }

      // 3) Reativa registros previamente inativos, atualiza padrão ou cria novos vínculos.
      const roscaPorId = new Map(rowsRosca.map((r) => [r.rosca_conexao, r]));
      for (const id of roscaIds) {
        const existente = roscaPorId.get(id);
        const ehPadrao = id === roscaPadrao;
        if (existente) {
          if (!existente.ativo || (ehPadrao && !existente.padrao_da_familia)) {
            await familiaVariacoesService.patchRoscaPermitida(existente.id, {
              ativo: true,
              padrao_da_familia: ehPadrao,
            });
          }
          continue;
        }
        await familiaVariacoesService.addRoscaPermitida({
          familia: familiaId,
          rosca_conexao: id,
          padrao_da_familia: ehPadrao,
        });
      }

      const schedulePorId = new Map(rowsSchedule.map((r) => [r.schedule, r]));
      for (const id of scheduleIds) {
        const existente = schedulePorId.get(id);
        const ehPadrao = id === schedulePadrao;
        if (existente) {
          if (!existente.ativo || (ehPadrao && !existente.padrao_da_familia)) {
            await familiaVariacoesService.patchSchedulePermitido(existente.id, {
              ativo: true,
              padrao_da_familia: ehPadrao,
            });
          }
          continue;
        }
        await familiaVariacoesService.addSchedulePermitido({
          familia: familiaId,
          schedule: id,
          padrao_da_familia: ehPadrao,
        });
      }

      const polegadaPorChave = new Map(rowsPolegada.map((r) => [`${r.polegada}:${r.tipo}`, r]));
      for (const [polegadaId, tipo] of Object.entries(polegadaTipos)) {
        const chave = `${polegadaId}:${tipo}`;
        const existente = polegadaPorChave.get(chave);
        if (existente) {
          if (!existente.ativo) {
            await familiaVariacoesService.patchPolegadaPermitida(existente.id, { ativo: true });
          }
          continue;
        }
        await familiaVariacoesService.addPolegadaPermitida({
          familia: familiaId,
          polegada: Number(polegadaId),
          tipo,
        });
      }

      await recarregarDominio();
      return true;
    } catch (e) {
      reportarErro(apiErrorMessage(e, { fallback: 'Não foi possível salvar o domínio da família.' }));
      return false;
    } finally {
      setSalvando(false);
    }
  }, [
    familiaId,
    polegadaTipos,
    recarregarDominio,
    reportarErro,
    roscaIds,
    roscaPadrao,
    rowsPolegada,
    rowsRosca,
    rowsSchedule,
    scheduleIds,
    schedulePadrao,
  ]);

  useImperativeHandle(dominioRef, () => ({ salvarDominio: salvar }), [salvar]);

  const nenhumaSecaoAplicavel = !mostrarRoscas && !mostrarSchedules && !mostrarPolegadas;

  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex items-center gap-2">
          <Loader2
            className={`h-4 w-4 text-muted-foreground ${carregandoDominio ? 'animate-spin' : 'invisible'}`}
          />
          <CardTitle className="text-base">Medidas, roscas e espessuras desta família</CardTitle>
        </div>
        <CardDescription className="text-xs">
          Define padrões e atalhos para acelerar o cadastro do produto — não bloqueia o uso de
          outras opções do catálogo. O item marcado com o seletor circular já vem sugerido por
          padrão.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        {nenhumaSecaoAplicavel ? (
          <p className="text-xs text-muted-foreground rounded-md border border-dashed border-border bg-muted/20 px-3 py-2.5">
            A regra de código e o tipo dimensional selecionados não utilizam rosca, schedule ou
            polegada cadastrados por domínio.
          </p>
        ) : (
          <>
            {(mostrarRoscas || mostrarSchedules) && (
              <div
                className={
                  mostrarRoscas && mostrarSchedules
                    ? 'grid grid-cols-1 lg:grid-cols-2 gap-5'
                    : 'grid grid-cols-1 gap-5'
                }
              >
                {mostrarRoscas && (
                  <div>
                    <Label className="text-sm font-medium mb-1.5 block">Roscas / conexões</Label>
                    <div className="max-h-56 overflow-y-auto rounded-md border border-border p-2 space-y-1">
                      {carregandoCatalogo ? (
                        <p className="text-xs text-muted-foreground px-1 py-2">Carregando roscas…</p>
                      ) : roscas.length === 0 ? (
                        <p className="text-xs text-muted-foreground px-1 py-2">
                          Nenhuma rosca cadastrada.
                        </p>
                      ) : (
                        roscas.map((r) => (
                          <div key={r.id} className="flex items-center gap-2">
                            <input
                              type="radio"
                              name="rosca-padrao"
                              aria-label={`Padrão ${etiquetaRosca(r)}`}
                              className="h-3.5 w-3.5 shrink-0 disabled:opacity-40"
                              disabled={!roscaIds.includes(r.id)}
                              checked={roscaPadrao === r.id}
                              onChange={() => setRoscaPadrao(r.id)}
                            />
                            <Checkbox
                              id={`rosca-${r.id}`}
                              checked={roscaIds.includes(r.id)}
                              onCheckedChange={(v) => toggleRosca(r.id, v === true)}
                            />
                            <Label
                              htmlFor={`rosca-${r.id}`}
                              className="cursor-pointer font-normal text-xs flex-1 truncate"
                            >
                              {etiquetaRosca(r)}
                            </Label>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}

                {mostrarSchedules && (
                  <div>
                    <Label className="text-sm font-medium mb-1.5 block">
                      Espessura da parede (schedule)
                    </Label>
                    <div className="max-h-56 overflow-y-auto rounded-md border border-border p-2 space-y-1">
                      {carregandoCatalogo ? (
                        <p className="text-xs text-muted-foreground px-1 py-2">
                          Carregando schedules…
                        </p>
                      ) : schedules.length === 0 ? (
                        <p className="text-xs text-muted-foreground px-1 py-2">
                          Nenhum schedule cadastrado.
                        </p>
                      ) : (
                        schedules.map((s) => (
                          <div key={s.id} className="flex items-center gap-2">
                            <input
                              type="radio"
                              name="schedule-padrao"
                              aria-label={`Padrão ${s.codigo_schedule}`}
                              className="h-3.5 w-3.5 shrink-0 disabled:opacity-40"
                              disabled={!scheduleIds.includes(s.id)}
                              checked={schedulePadrao === s.id}
                              onChange={() => setSchedulePadrao(s.id)}
                            />
                            <Checkbox
                              id={`schedule-${s.id}`}
                              checked={scheduleIds.includes(s.id)}
                              onCheckedChange={(v) => toggleSchedule(s.id, v === true)}
                            />
                            <Label
                              htmlFor={`schedule-${s.id}`}
                              className="cursor-pointer font-normal text-xs flex-1 truncate"
                            >
                              {(s.codigo || s.codigo_schedule) + ' — ' + s.descricao}
                            </Label>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            {mostrarPolegadas && (
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                  <div className="flex items-center gap-2">
                    <Label className="text-sm font-medium">Medidas (polegadas)</Label>
                    {tiposMedidaCompativeis.length > 0 && !mostrarTodasPolegadas && (
                      <Badge variant="secondary" className="text-[10px]">
                        Tipo: {tiposMedidaCompativeis.join(' / ')}
                      </Badge>
                    )}
                  </div>
                  {tiposMedidaCompativeis.length > 0 && (
                    <button
                      type="button"
                      className="text-xs text-primary underline underline-offset-2 hover:no-underline"
                      onClick={() => setMostrarTodasPolegadas((v) => !v)}
                    >
                      {mostrarTodasPolegadas
                        ? `Filtrar por ${tiposMedidaCompativeis.join('/')}`
                        : 'Mostrar todas (NPS e OD)'}
                    </button>
                  )}
                </div>
                <Input
                  className="h-9 mb-2"
                  value={filtroPolegada}
                  onChange={(e) => setFiltroPolegada(e.target.value)}
                  placeholder="Filtrar por código ou descrição…"
                />
                <div className="max-h-64 overflow-y-auto rounded-md border border-border p-2 space-y-1">
                  {carregandoCatalogo ? (
                    <p className="text-xs text-muted-foreground px-1 py-2">
                      Carregando polegadas…
                    </p>
                  ) : polegadasVisiveis.length === 0 ? (
                    <p className="text-xs text-muted-foreground px-1 py-2">
                      Nenhuma polegada encontrada.
                    </p>
                  ) : (
                    polegadasVisiveis.map((p) => {
                      const tipo = polegadaTipos[p.id];
                      return (
                        <div key={p.id} className="flex items-center gap-2">
                          <Checkbox
                            id={`polegada-${p.id}`}
                            checked={tipo !== undefined}
                            onCheckedChange={(v) => togglePolegada(p.id, v === true)}
                          />
                          <Label
                            htmlFor={`polegada-${p.id}`}
                            className="cursor-pointer font-normal text-xs flex-1 truncate"
                          >
                            {(p.codigo || p.codigo_oficial || '—') + ' — ' + p.descricao}
                            {p.tipo_medida ? ` (${p.tipo_medida})` : ''}
                          </Label>
                          {tipo && (
                            <Select
                              value={tipo}
                              onValueChange={(v) =>
                                setPolegadaTipos((prev) => ({
                                  ...prev,
                                  [p.id]: v as TipoPolegadaPermitida,
                                }))
                              }
                            >
                              <SelectTrigger className="h-8 w-32 text-xs">
                                <SelectValue />
                              </SelectTrigger>
                              <SelectContent>
                                {OPCOES_TIPO_POLEGADA.map((o) => (
                                  <SelectItem key={o.value} value={o.value}>
                                    {o.label}
                                  </SelectItem>
                                ))}
                              </SelectContent>
                            </Select>
                          )}
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            )}
          </>
        )}

        <p className="text-xs text-muted-foreground pt-2 border-t border-border">
          {roscaIds.length} rosca(s), {scheduleIds.length} espessura(s) e{' '}
          {Object.keys(polegadaTipos).length} medida(s) marcadas como atalho — salvas junto com a
          família.
        </p>
      </CardContent>
    </Card>
  );
}

export const FamiliaDominioCard = forwardRef<FamiliaDominioHandle, FamiliaDominioCardProps>(
  function FamiliaDominioCard(props, ref) {
    return <FamiliaDominioCardConteudo {...props} dominioRef={ref} />;
  },
);
