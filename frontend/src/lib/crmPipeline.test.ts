import { describe, expect, it } from 'vitest';
import {
  agruparOportunidadesPorEtapa,
  calcularDiasSemMovimentacao,
  calcularReceitaPonderada,
  classificarAtividadePendente,
  classificarPrazoData,
  etapaAnteriorPipeline,
  isOportunidadeEstagnada,
  proximaEtapaPipeline,
  resumirFunilLocal,
  validarTransicaoOportunidade,
} from '@/lib/crmPipeline';
import type { CrmOportunidade } from '@/services/api/crm';

describe('crmPipeline helpers', () => {
  it('calcula receita ponderada como valor_estimado * probabilidade / 100', () => {
    expect(calcularReceitaPonderada('10000.00', 25)).toBe(2500);
    expect(calcularReceitaPonderada(45000, 75)).toBe(33750);
    expect(calcularReceitaPonderada('0', 80)).toBe(0);
    expect(calcularReceitaPonderada('5000', 0)).toBe(0);
  });

  it('classifica prazos de data relativa ao dia atual', () => {
    expect(classificarPrazoData('2026-12-06', '2026-12-07')).toBe('ATRASADA');
    expect(classificarPrazoData('2026-12-07', '2026-12-07')).toBe('HOJE');
    expect(classificarPrazoData('2026-12-09', '2026-12-07')).toBe('PROXIMA');
    expect(classificarPrazoData('2026-12-20', '2026-12-07')).toBe('FUTURA');
    expect(classificarPrazoData(null, '2026-12-07')).toBe('SEM_DATA');
  });

  it('classifica atividades pendentes vencidas, hoje e futuras', () => {
    const agora = new Date('2026-12-07T15:00:00');
    expect(classificarAtividadePendente({ status: 'PENDENTE', agendada_para: '2026-12-07T10:00:00' }, agora)).toBe('VENCIDA');
    expect(classificarAtividadePendente({ status: 'PENDENTE', agendada_para: '2026-12-07T18:00:00' }, agora)).toBe('HOJE');
    expect(classificarAtividadePendente({ status: 'PENDENTE', agendada_para: '2026-12-09T10:00:00' }, agora)).toBe('FUTURA');
    expect(classificarAtividadePendente({ status: 'CONCLUIDA', agendada_para: '2026-12-01T10:00:00' }, agora)).toBe('SEM_DATA');
  });

  it('resume funil local por etapa, receita ponderada e alertas', () => {
    const opps = [
      {
        id: 1,
        status: 'ABERTA',
        etapa: 'QUALIFICACAO',
        valor_estimado: '10000.00',
        probabilidade: 30,
        proxima_acao: '2026-12-05',
        previsao_fechamento: '2026-12-06',
      },
      {
        id: 2,
        status: 'ABERTA',
        etapa: 'PROPOSTA',
        valor_estimado: '20000.00',
        probabilidade: 50,
        proxima_acao: '2026-12-07',
        previsao_fechamento: '2026-12-15',
      },
      {
        id: 3,
        status: 'GANHA',
        etapa: 'FECHAMENTO',
        valor_estimado: '80000.00',
        probabilidade: 100,
        proxima_acao: null,
        previsao_fechamento: null,
      },
    ] as CrmOportunidade[];

    const resumo = resumirFunilLocal(opps, '2026-12-07');
    expect(resumo.total_abertas).toBe(2);
    expect(resumo.total_ganhas).toBe(1);
    expect(resumo.valor_total_aberto).toBe(30000);
    expect(resumo.receita_ponderada).toBe(13000);
    expect(resumo.proximas_acoes_atrasadas).toBe(1);
    expect(resumo.proximas_acoes_hoje).toBe(1);
    expect(resumo.previsoes_vencidas).toBe(1);
    expect(resumo.por_etapa.find((e) => e.etapa === 'PROPOSTA')?.receita_ponderada).toBe(10000);
  });

  it('identifica estagnacao, agrupa kanban por etapa e valida transicoes controladas', () => {
    const agora = new Date('2026-12-20T12:00:00Z');
    const opps = [
      {
        id: 11,
        titulo: 'Opp Estagnada',
        status: 'ABERTA',
        etapa: 'QUALIFICACAO',
        responsavel_id: 2,
        responsavel_nome: 'Ana',
        valor_estimado: '10000.00',
        probabilidade: 50,
        previsao_fechamento: '2026-12-30',
        proxima_acao: null,
        atualizado_em: '2026-12-01T10:00:00Z',
      },
      {
        id: 12,
        titulo: 'Opp Recente',
        status: 'ABERTA',
        etapa: 'PROPOSTA',
        responsavel_id: 3,
        responsavel_nome: 'Carlos',
        valor_estimado: '20000.00',
        probabilidade: 75,
        previsao_fechamento: '2027-01-15',
        proxima_acao: null,
        atualizado_em: '2026-12-18T10:00:00Z',
      },
      {
        id: 13,
        titulo: 'Opp Ganha Antiga',
        status: 'GANHA',
        etapa: 'FECHAMENTO',
        responsavel_id: 2,
        responsavel_nome: 'Ana',
        valor_estimado: '50000.00',
        probabilidade: 100,
        previsao_fechamento: null,
        proxima_acao: null,
        atualizado_em: '2026-11-01T10:00:00Z',
      },
    ] as CrmOportunidade[];

    expect(calcularDiasSemMovimentacao(opps[0], agora)).toBe(19);
    expect(isOportunidadeEstagnada(opps[0], 14, agora)).toBe(true);
    expect(isOportunidadeEstagnada(opps[1], 14, agora)).toBe(false);
    expect(isOportunidadeEstagnada(opps[2], 14, agora)).toBe(false);

    expect(proximaEtapaPipeline('QUALIFICACAO')).toBe('ESPECIFICACAO');
    expect(proximaEtapaPipeline('FECHAMENTO')).toBeNull();
    expect(etapaAnteriorPipeline('QUALIFICACAO')).toBeNull();
    expect(etapaAnteriorPipeline('PROPOSTA')).toBe('ESPECIFICACAO');

    expect(
      validarTransicaoOportunidade({ statusAtual: 'ABERTA', novoStatus: 'PERDIDA', motivoPerda: '  ' }).permitido,
    ).toBe(false);
    expect(
      validarTransicaoOportunidade({ statusAtual: 'GANHA', novaEtapa: 'NEGOCIACAO' }).permitido,
    ).toBe(false);
    expect(
      validarTransicaoOportunidade({ statusAtual: 'ABERTA', novaEtapa: 'NEGOCIACAO' }).permitido,
    ).toBe(true);

    const colunas = agruparOportunidadesPorEtapa(opps, 14, agora);
    expect(colunas).toHaveLength(5);
    expect(colunas[0].etapa).toBe('QUALIFICACAO');
    expect(colunas[0].estagnadas).toBe(1);
    expect(colunas[2].etapa).toBe('PROPOSTA');
    expect(colunas[2].receita_ponderada).toBe(15000);

    const resumo = resumirFunilLocal(opps, '2026-12-20', 14, agora);
    expect(resumo.estagnadas_total).toBe(1);
    expect(resumo.por_responsavel?.map((r) => r.responsavel_nome)).toEqual(['Carlos', 'Ana']);
    expect(resumo.forecast_mensal?.map((f) => f.competencia)).toEqual(['2026-12', '2027-01']);
  });
});
