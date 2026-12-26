import { describe, expect, it } from 'vitest';
import { resolveNavigation } from '@/config/navigation';

/** Lote 1: rotas novas têm breadcrumb do contrato, nunca genérico. */
describe('Lote 1 — breadcrumb das telas dedicadas', () => {
  it.each([
    ['/minha-conta/editar', 'Editar meus dados'],
    ['/contabil', 'Plano de Contas'],
    ['/contabil/balancete', 'Balancete'],
    ['/contabil/contas/nova', 'Nova conta contábil'],
    ['/contabil/contas/7/editar', 'Editar conta contábil'],
    ['/contabil/contas/7/excluir', 'Excluir conta contábil'],
    ['/produtos/7/excluir', 'Excluir produto'],
    ['/materiais/7/excluir', 'Excluir material'],
    ['/familias/7/excluir', 'Excluir família'],
    ['/familias/7/inativar', 'Inativar família'],
    ['/familias/7/reativar', 'Reativar família'],
    ['/corridas/nova', 'Nova corrida'],
    ['/corridas/7/editar', 'Editar corrida'],
    ['/corridas/7/excluir', 'Excluir corrida'],
    ['/crm/leads/7/excluir', 'Excluir interessado'],
    ['/crm/oportunidades/7/excluir', 'Excluir oportunidade'],
    ['/crm/atividades/7/excluir', 'Excluir atividade'],
    ['/pedidos-compra/7/excluir', 'Excluir pedido de compra'],
  ])('%s resolve para %s', (path, label) => {
    const resolved = resolveNavigation(path);
    expect(resolved.currentLabel).toBe(label);
    expect(resolved.breadcrumbs.map((crumb) => crumb.label)).not.toContain('Página');
    expect(resolved.breadcrumbs[0]?.label).toBe('Início');
  });

  it('Contábil tem abas Plano de Contas e Balancete', () => {
    expect(resolveNavigation('/contabil').tab?.label).toBe('Plano de Contas');
    expect(resolveNavigation('/contabil/balancete').tab?.label).toBe('Balancete');
    expect(resolveNavigation('/contabil').module?.label).toBe('Contábil');
  });
});
