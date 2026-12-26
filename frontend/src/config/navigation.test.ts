import { describe, expect, it } from 'vitest';
import { NAVIGATION_MODULES, resolveNavigation, searchNavigationFunctions } from './navigation';

describe('contrato de navegação do Lote 0', () => {
  it('resolve módulo, aba e breadcrumb de detalhe sem cair em Página', () => {
    const resolved = resolveNavigation('/clientes/42/edit');
    expect(resolved.module?.label).toBe('Cadastros');
    expect(resolved.tab?.label).toBe('Clientes');
    expect(resolved.breadcrumbs.map((item) => item.label)).toEqual([
      'Início',
      'Cadastros',
      'Clientes',
      'Editar cliente',
    ]);
  });

  it('resolve conferência fiscal e contingência dentro de Fiscal', () => {
    expect(resolveNavigation('/nfe-entrada/9/conferencia').breadcrumbs.map((item) => item.label)).toEqual([
      'Início',
      'Fiscal',
      'Notas de compra antigas (histórico)',
      'Conferência de entrada',
    ]);
    expect(resolveNavigation('/nfe-saida/122/emitir-contingencia').tab?.id).toBe('saida');
  });

  it('resolve relatório financeiro e rateio', () => {
    expect(resolveNavigation('/financeiro/relatorios/categorias').breadcrumbs.map((item) => item.label)).toEqual([
      'Início',
      'Financeiro',
      'Relatórios',
      'Por categoria',
    ]);
    expect(resolveNavigation('/financeiro/titulos/7/rateio').tab?.id).toBe('titulos');
  });

  it('hub de módulo tem breadcrumb próprio', () => {
    const resolved = resolveNavigation('/modulos/fiscal');
    expect(resolved.module?.id).toBe('fiscal');
    expect(resolved.breadcrumbs.map((item) => item.label)).toEqual(['Início', 'Fiscal']);
  });

  it('busca de telas ignora acentos e encontra função pelo módulo', () => {
    const results = searchNavigationFunctions('conciliacao bancaria');
    expect(results.some((item) => item.path === '/financeiro/conciliacao')).toBe(true);
  });

  it('/representacao resolve no contrato e Cadastros do Financeiro não é aba do protótipo', () => {
    const cadastros = resolveNavigation('/financeiro/cadastros');
    expect(cadastros.module?.id).toBe('financeiro');
    expect(cadastros.tab).toBeNull();
    const rep = resolveNavigation('/representacao');
    expect(rep.module?.id).toBe('representacao');
    expect(rep.breadcrumbs.map((item) => item.label)).toEqual([
      'Início',
      'Representação Comercial',
      'Resumo da representação',
    ]);
  });

  it('nenhum cartão visível do hub repete ícone dentro do módulo', () => {
    for (const module of NAVIGATION_MODULES) {
      const icons = module.functions
        .filter((item) => item.showInHub !== false)
        .map((item) => item.icon.displayName ?? item.icon.name);
      expect(new Set(icons).size, module.label).toBe(icons.length);
    }
  });

  it('resolve Auditoria, item e confirmações da NF-e com breadcrumb', () => {
    expect(resolveNavigation('/auditoria').breadcrumbs.map((item) => item.label)).toEqual([
      'Início',
      'Auditoria',
      'Eventos de auditoria',
    ]);
    expect(resolveNavigation('/auditoria/eventos/42').breadcrumbs.map((item) => item.label)).toEqual([
      'Início',
      'Auditoria',
      'Eventos de auditoria',
      'Detalhe do evento',
    ]);
    expect(resolveNavigation('/nfe-saida/9/itens/31').breadcrumbs.map((item) => item.label)).toEqual([
      'Início',
      'Fiscal',
      'Notas fiscais de venda (NF-e)',
      'Item da NF-e',
    ]);
    expect(resolveNavigation('/nfe-entrada/10/itens/7').currentLabel).toBe('Item da conferência');
    expect(resolveNavigation('/nfe-entrada/10/reabrir').currentLabel).toBe('Reabrir conferência');
    expect(resolveNavigation('/nfe-saida/9/descartar-rascunho').currentLabel).toBe('Descartar rascunho');
    expect(resolveNavigation('/chatter/anexos/77/excluir').currentLabel).toBe('Excluir anexo');
  });

  it('todo módulo com abas aponta para rotas declaradas nas funções', () => {
    for (const module of NAVIGATION_MODULES) {
      const functionPaths = new Set(module.functions.map((item) => item.path));
      for (const tab of module.tabs) {
        expect(functionPaths.has(tab.path), `${module.label} > ${tab.label}`).toBe(true);
      }
    }
  });
});
