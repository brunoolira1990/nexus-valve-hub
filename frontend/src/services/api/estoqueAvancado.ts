import api from './config';
import type {
  DepositoEstoque,
  InventarioEstoque,
  ItemInventarioEstoque,
  LocalizacaoEstoque,
  MovimentacaoEstoqueManual,
  PainelEstoqueAvancado,
  ParametroEstoqueProduto,
  ReservaEstoque,
  ResumoInventariosEstoque,
  ResumoReservasEstoque,
  StatusInventarioEstoque,
  StatusReservaEstoque,
} from '@/types/estoqueAvancado';

const base = 'estoque-avancado/';
type ListResponse<T> = T[] | { results?: T[] };

function unwrapList<T>(payload: ListResponse<T>): T[] {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.results)) return payload.results;
  throw new Error('Resposta inesperada da API de estoque avançado.');
}

export const estoqueAvancadoService = {
  painel: async () => (await api.get<PainelEstoqueAvancado>(`${base}painel/`)).data,

  listDepositos: async () =>
    unwrapList((await api.get<ListResponse<DepositoEstoque>>(`${base}depositos/`)).data),
  createDeposito: async (dados: { codigo: string; nome: string; endereco?: string }) =>
    (await api.post<DepositoEstoque>(`${base}depositos/`, dados)).data,

  listLocalizacoes: async (deposito?: number) =>
    unwrapList(
      (
        await api.get<ListResponse<LocalizacaoEstoque>>(`${base}localizacoes/`, {
          params: deposito ? { deposito } : undefined,
        })
      ).data,
    ),
  createLocalizacao: async (dados: { deposito: number; codigo: string; descricao?: string }) =>
    (await api.post<LocalizacaoEstoque>(`${base}localizacoes/`, dados)).data,

  listParametros: async (search?: string) =>
    unwrapList(
      (
        await api.get<ListResponse<ParametroEstoqueProduto>>(`${base}parametros/`, {
          params: search ? { search } : undefined,
        })
      ).data,
    ),
  createParametro: async (dados: Record<string, unknown>) =>
    (await api.post<ParametroEstoqueProduto>(`${base}parametros/`, dados)).data,
  updateParametro: async (id: number, dados: Record<string, unknown>) =>
    (await api.patch<ParametroEstoqueProduto>(`${base}parametros/${id}/`, dados)).data,

  listReservas: async (params?: { search?: string; status?: StatusReservaEstoque | '' }) =>
    unwrapList(
      (
        await api.get<ListResponse<ReservaEstoque>>(`${base}reservas/`, {
          params: {
            search: params?.search || undefined,
            status: params?.status || undefined,
          },
        })
      ).data,
    ),
  resumoReservas: async () =>
    (await api.get<ResumoReservasEstoque>(`${base}reservas/resumo/`)).data,
  createReserva: async (dados: Record<string, unknown>) =>
    (await api.post<ReservaEstoque>(`${base}reservas/`, dados)).data,
  cancelarReserva: async (id: number) =>
    (await api.post<ReservaEstoque>(`${base}reservas/${id}/cancelar/`, {})).data,
  consumirReserva: async (id: number) =>
    (await api.post<ReservaEstoque>(`${base}reservas/${id}/consumir/`, {})).data,

  listInventarios: async (params?: { search?: string; status?: StatusInventarioEstoque | '' }) =>
    unwrapList(
      (
        await api.get<ListResponse<InventarioEstoque>>(`${base}inventarios/`, {
          params: {
            search: params?.search || undefined,
            status: params?.status || undefined,
          },
        })
      ).data,
    ),
  resumoInventarios: async () =>
    (await api.get<ResumoInventariosEstoque>(`${base}inventarios/resumo/`)).data,
  createInventario: async (dados: Record<string, unknown>) =>
    (await api.post<InventarioEstoque>(`${base}inventarios/`, dados)).data,
  gerarItensInventario: async (id: number) =>
    (
      await api.post<{ itens_criados: number; inventario: InventarioEstoque }>(
        `${base}inventarios/${id}/gerar-itens/`,
        {},
      )
    ).data,
  listItensInventario: async (id: number, search?: string) =>
    (
      await api.get<ItemInventarioEstoque[]>(`${base}inventarios/${id}/itens/`, {
        params: search ? { search } : undefined,
      })
    ).data,
  contarItemInventario: async (
    id: number,
    dados: { item_id: number; quantidade_contada: string; observacao?: string },
  ) =>
    (await api.post<ItemInventarioEstoque>(`${base}inventarios/${id}/contar/`, dados)).data,
  concluirInventario: async (id: number) =>
    (await api.post<InventarioEstoque>(`${base}inventarios/${id}/concluir/`, {})).data,
  aplicarAjustesInventario: async (id: number) =>
    (
      await api.post<{ ajustes_aplicados: number }>(
        `${base}inventarios/${id}/aplicar-ajustes/`,
        {},
      )
    ).data,

  listMovimentacoes: async (search?: string) =>
    unwrapList(
      (
        await api.get<ListResponse<MovimentacaoEstoqueManual>>(`${base}movimentacoes/`, {
          params: search ? { search } : undefined,
        })
      ).data,
    ),
  createMovimentacao: async (dados: Record<string, unknown>) =>
    (await api.post<MovimentacaoEstoqueManual>(`${base}movimentacoes/`, dados)).data,
};
