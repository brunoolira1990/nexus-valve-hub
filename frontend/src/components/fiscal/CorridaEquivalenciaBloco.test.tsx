import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  CorridaEquivalenciaBloco,
  calcularConversaoUnidadeCompraEstoque,
  calcularPendenciasEstoqueItem,
  classificarTipoUnidade,
  detectarOperacaoConversao,
  detectarResultadoDesproporcional,
  montarPerguntaFatorConversao,
  resolverConversaoBidirecional,
  sugerirFatorConversaoProduto,
} from '@/components/fiscal/CorridaEquivalenciaBloco';
import { ConferenceStepper } from '@/components/fiscal/ConferenceStepper';
import type { ItemConferenciaNFeEntrada, Produto } from '@/types';

const itemBase = (patch: Partial<ItemConferenciaNFeEntrada> = {}): ItemConferenciaNFeEntrada =>
  ({
    id: 181,
    item_nfe_historico: 181,
    produto_id: 10,
    status: 'PRODUTO_VINCULADO',
    corrida: '',
    lote: '',
    corridas_split: [],
    equivalencias: [],
    unidade_nf: 'M',
    quantidade_nf: 4,
    valor_unitario_nf: 100,
    valor_total_nf: 400,
    dados_nf: {
      codigo_fornecedor: 'TUBO-117',
      descricao_fornecedor: 'Tubo Inox Ø117mm',
      ncm: '73044100',
      cfop: '5102',
      unidade_nf: 'M',
    },
    ...patch,
  }) as ItemConferenciaNFeEntrada;

afterEach(() => {
  cleanup();
});

describe('CorridaEquivalenciaBloco (Spec E — Polimento V2)', () => {
  it('estado inativo: exibe botões "Dividir" e "Equivalência" com tooltips claros e sem links soltos', () => {
    const onSaveSplits = vi.fn();
    const onSaveEquivalencias = vi.fn();

    render(
      <CorridaEquivalenciaBloco
        item={itemBase()}
        onChangeCorrida={vi.fn()}
        onChangeLote={vi.fn()}
        onSaveSplits={onSaveSplits}
        onSaveEquivalencias={onSaveEquivalencias}
      />,
    );

    const btnDividir = screen.getByTestId('btn-dividir-corrida-181');
    const btnEquiv = screen.getByTestId('btn-informar-equivalencia-181');

    expect(btnDividir).toHaveTextContent('Dividir');
    expect(btnDividir).toHaveAttribute(
      'title',
      'Quebre esta entrada em múltiplas corridas/lotes específicos',
    );
    expect(btnEquiv).toHaveTextContent('Equivalência');
    expect(btnEquiv).toHaveAttribute(
      'title',
      'Definir composição física (ex: metros, barras, peso) para este item',
    );
    expect(screen.queryByText('Dividir por corrida')).toBeNull();
    expect(screen.queryByText('Informar equivalência')).toBeNull();

    // Abrir modal de divisão e salvar aplica splits iniciais
    fireEvent.click(btnDividir);
    expect(screen.getByTestId('secao-divisoes-body-181')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('btn-salvar-divisoes-181'));
    expect(onSaveSplits).toHaveBeenCalledTimes(1);
    expect(onSaveSplits.mock.calls[0][0]).toHaveLength(2);
  });

  it('estado ativo: exibe badge verde "2 divisões" + "Editar Divisões" e badge azul "Composição OK" + resumo + "Ver Detalhes"', () => {
    const onSaveSplits = vi.fn();
    const onSaveEquivalencias = vi.fn();

    render(
      <CorridaEquivalenciaBloco
        item={itemBase({
          controla_composicao_fisica_efetivo: true,
          corridas_split: [
            { ordem: 1, corrida: 'C-01', lote: 'L-A', quantidade: '2.000' },
            { ordem: 2, corrida: 'C-02', lote: 'L-B', quantidade: '2.000' },
          ],
          equivalencias: [
            { ordem: 1, qtd_barras: 2, comprimento_unitario_m: '2.000', metros: '4.000' },
          ],
        })}
        onChangeCorrida={vi.fn()}
        onChangeLote={vi.fn()}
        onSaveSplits={onSaveSplits}
        onSaveEquivalencias={onSaveEquivalencias}
      />,
    );

    const badgeDivisoes = screen.getByTestId('badge-divisoes-ativo-181');
    expect(badgeDivisoes).toHaveTextContent('2 divisões');
    expect(badgeDivisoes.className).toContain('bg-success-soft');
    expect(screen.getByTestId('btn-editar-divisoes-181')).toHaveTextContent('Editar Divisões');

    const badgeEquiv = screen.getByTestId('badge-equivalencia-ativo-181');
    expect(badgeEquiv).toHaveTextContent('Composição OK');
    expect(badgeEquiv).toHaveTextContent('2× 2.00m (4.00m)');
    expect(badgeEquiv.className).toContain('bg-info-soft');
    expect(screen.getByTestId('btn-ver-equivalencia-181')).toHaveTextContent('Ver Detalhes');

    // Abrir modal de equivalência e clicar em Remover limpa equivalências
    fireEvent.click(screen.getByTestId('btn-ver-equivalencia-181'));
    expect(screen.getByTestId('secao-equivalencia-body-181')).toBeInTheDocument();
    fireEvent.click(screen.getByTestId('btn-remover-equivalencia-181'));
    expect(onSaveEquivalencias).toHaveBeenCalledWith([]);
  });

  it('pendência crítica: destaca botão de equivalência em âmbar quando composição obrigatória falta e reflete no Stepper ("Estoque • 1 pendência")', () => {
    const produtoComposicao = {
      id: 10,
      controla_composicao_fisica_efetivo: true,
    } as unknown as Produto;
    const itemPendente = itemBase({ controla_composicao_fisica_efetivo: true, equivalencias: [] });

    const pend = calcularPendenciasEstoqueItem(itemPendente, produtoComposicao);
    expect(pend.equivalenciaObrigatoriaFaltando).toBe(true);
    expect(pend.temPendenciaCritica).toBe(true);

    render(
      <>
        <ConferenceStepper
          recepcaoConcluida={true}
          recepcaoPendencias={0}
          fiscalConcluido={true}
          fiscalPendencias={0}
          estoqueAplicado={false}
          estoquePendencias={1}
          financeiroGerado={false}
          onSelectEtapa={vi.fn()}
        />
        <CorridaEquivalenciaBloco
          item={itemPendente}
          produto={produtoComposicao}
          onChangeCorrida={vi.fn()}
          onChangeLote={vi.fn()}
          onSaveSplits={vi.fn()}
          onSaveEquivalencias={vi.fn()}
        />
      </>,
    );

    expect(screen.getByTestId('cockpit-step-estoque')).toHaveTextContent('Estoque • 1 pendência');
    const btnEquiv = screen.getByTestId('btn-informar-equivalencia-181');
    expect(btnEquiv.className).toContain('bg-warning-soft');
    expect(screen.getByTestId('badge-equivalencia-pendente-181')).toHaveTextContent('Pendente');
  });

  it('Conversor Universal (V4.6): suporta Divisão (KG→PC, L→GF), Multiplicação (CX→UN), impede divisão por zero, alterna labels e pré-preenche do cadastro técnico', () => {
    // Cenário A (Peso - Divisão): 100 KG ÷ 5 KG/PC = 20 PC
    expect(detectarOperacaoConversao('KG', 'PC')).toBe('dividir');
    const cenA = calcularConversaoUnidadeCompraEstoque(100, 5, 'dividir');
    expect(cenA.valido).toBe(true);
    expect(cenA.qtdExata).toBe(20);
    expect(cenA.fracionaria).toBe(false);

    // Cenário B (Volume - Divisão): 50 L ÷ 10 L/GF = 5 GF
    expect(detectarOperacaoConversao('L', 'GF')).toBe('dividir');
    const cenB = calcularConversaoUnidadeCompraEstoque(50, 10, 'dividir');
    expect(cenB.valido).toBe(true);
    expect(cenB.qtdExata).toBe(5);
    expect(cenB.fracionaria).toBe(false);

    // Cenário C (Caixa - Multiplicação): 10 CX × 12 UN/CX = 120 UN
    expect(detectarOperacaoConversao('CX', 'UN')).toBe('multiplicar');
    const cenC = calcularConversaoUnidadeCompraEstoque(10, 12, 'multiplicar');
    expect(cenC.valido).toBe(true);
    expect(cenC.qtdExata).toBe(120);
    expect(cenC.fracionaria).toBe(false);

    // Validação: impedir divisão por zero
    const divZero = calcularConversaoUnidadeCompraEstoque(100, 0, 'dividir');
    expect(divZero.valido).toBe(false);
    expect(divZero.erro).toContain('divisão por zero');

    // Validação de perguntas naturais (V4.7) e heurística de sanidade
    expect(montarPerguntaFatorConversao('M', 'BR', 'dividir')).toBe(
      'Cada Barra (BR) tem quantos Metros (M)?',
    );
    expect(montarPerguntaFatorConversao('CX', 'UN', 'multiplicar')).toBe(
      'Cada Caixa (CX) contém quantas Unidades (UN)?',
    );
    expect(
      detectarResultadoDesproporcional({
        qtdNf: 1,
        qtdEstoque: 1000,
        temCadastroPrevio: false,
        unidadeOrigem: 'KG',
        unidadeDestino: 'PC',
      }),
    ).toBe(true);

    // Pré-preenchimento a partir do cadastro técnico do produto
    const prodCadastro = {
      id: 10,
      unidade_estoque_efetiva: 'BR',
      comprimento_padrao_barra_m_efetivo: 6,
    } as unknown as Produto;
    const sug = sugerirFatorConversaoProduto('M', 'BR', prodCadastro);
    expect(sug.fator).toBe(6);
    expect(sug.operacao).toBe('dividir');
    expect(sug.origem).toBe('Preenchido pelo cadastro técnico');

    const onSaveEquivalencias = vi.fn();
    render(
      <CorridaEquivalenciaBloco
        item={itemBase({ quantidade_nf: 60, unidade_nf: 'M' })}
        produto={prodCadastro}
        onChangeCorrida={vi.fn()}
        onChangeLote={vi.fn()}
        onSaveSplits={vi.fn()}
        onSaveEquivalencias={onSaveEquivalencias}
      />,
    );

    // Abre modal -> tabela manual oculta por padrão; pergunta natural + exemplo dinâmico visíveis
    fireEvent.click(screen.getByTestId('btn-informar-equivalencia-181'));
    expect(screen.queryByTestId('secao-manual-avancada-181')).toBeNull();
    expect(screen.getByTestId('secao-conversor-unidade-181')).toBeInTheDocument();
    expect(screen.getByTestId('conv-badge-produto-181')).toHaveTextContent(
      'Preenchido pelo cadastro técnico',
    );
    expect(screen.getByTestId('conv-regra-label-181')).toHaveTextContent(
      'Cada Barra (BR) tem quantos Metros (M)?',
    );
    expect(screen.getByTestId('conv-fator-181')).toHaveValue(6);
    expect(screen.getByTestId('conv-exemplo-conta-181')).toHaveTextContent(
      'Ex: 60 M ÷ 6 M/Barra = 10 Barras',
    );
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('10.00 BR');

    // Testa Cenário C na UI: CX → UN muda automaticamente para Multiplicação (10 CX × 12 = 120.00 UN)
    fireEvent.change(screen.getByTestId('conv-qtd-nf-181'), { target: { value: '10' } });
    fireEvent.change(screen.getByTestId('conv-unidade-nf-181'), { target: { value: 'CX' } });
    fireEvent.change(screen.getByTestId('conv-unidade-estoque-181'), { target: { value: 'UN' } });
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '12' } });
    expect(screen.getByTestId('conv-op-multiplicar-181')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTestId('conv-regra-label-181')).toHaveTextContent(
      'Cada Caixa (CX) contém quantas Unidades (UN)?',
    );
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('120.00 UN');

    // Testa Cenário A na UI: KG → PC muda automaticamente para Divisão (100 KG ÷ 5 = 20.00 PC)
    fireEvent.change(screen.getByTestId('conv-qtd-nf-181'), { target: { value: '100' } });
    fireEvent.change(screen.getByTestId('conv-unidade-nf-181'), { target: { value: 'KG' } });
    fireEvent.change(screen.getByTestId('conv-unidade-estoque-181'), { target: { value: 'PC' } });
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '5' } });
    expect(screen.getByTestId('conv-op-dividir-181')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTestId('conv-regra-label-181')).toHaveTextContent(
      'Cada Peça (PC) tem quantos Quilos (KG)?',
    );
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('20.00 PC');

    // Validação de sanidade (1 KG ÷ 0.001 = 1000 PC sem cadastro prévio -> alerta amarelo)
    fireEvent.change(screen.getByTestId('conv-qtd-nf-181'), { target: { value: '1' } });
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '0.001' } });
    expect(screen.getByTestId('conv-alerta-sanidade-181')).toHaveTextContent(
      'Verifique o fator de conversão. O resultado parece desproporcional.',
    );

    // Testa divisão por zero bloqueando salvar
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '0' } });
    expect(screen.getByTestId('btn-salvar-equivalencia-181')).toBeDisabled();

    // Testa fracionário em PC (105 KG ÷ 10 = 10.50 PC) -> BR/PC/UN sempre inteiro: bloqueia salvar e sugere detalhamento manual
    fireEvent.change(screen.getByTestId('conv-qtd-nf-181'), { target: { value: '105' } });
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '10' } });
    expect(screen.getByTestId('conv-alerta-fracionario-181')).toHaveTextContent('10.50 PC');
    expect(screen.getByTestId('btn-salvar-equivalencia-181')).toBeDisabled();

    // Toggle explícito Multiplicar muda cálculo para inteiro (105 × 10 = 1050.00 PC) e libera salvar
    fireEvent.click(screen.getByTestId('conv-op-multiplicar-181'));
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('1050.00 PC');
    expect(screen.getByTestId('btn-salvar-equivalencia-181')).not.toBeDisabled();

    // Salva direto pelo botão principal
    fireEvent.click(screen.getByTestId('btn-salvar-equivalencia-181'));
    expect(onSaveEquivalencias).toHaveBeenCalledTimes(1);

    // Botão Igualdade (1:1) e expansão manual avançada
    cleanup();
    render(
      <CorridaEquivalenciaBloco
        item={itemBase({ id: 182, quantidade_nf: 1, unidade_nf: 'PC' })}
        onChangeCorrida={vi.fn()}
        onChangeLote={vi.fn()}
        onSaveSplits={vi.fn()}
        onSaveEquivalencias={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByTestId('btn-informar-equivalencia-182'));
    fireEvent.click(screen.getByTestId('btn-igualdade-direta-182'));
    expect(screen.getByTestId('conv-fator-182')).toHaveValue(1);
    expect(screen.getByTestId('conv-output-estoque-182')).toHaveTextContent('1.00 PC');
    fireEvent.click(screen.getByTestId('btn-toggle-manual-avancado-182'));
    expect(screen.getByTestId('secao-manual-avancada-182')).toBeInTheDocument();
  });

  it('Regressão V4.8 — 5 pares fixados por tipo de unidade (CONTÍNUA vs DISCRETA) + persistência do toggle manual e hint discreto', () => {
    // Classificação por tipo (desconhecida cai em DISCRETA por segurança)
    expect(classificarTipoUnidade('M')).toBe('CONTINUA');
    expect(classificarTipoUnidade('KG')).toBe('CONTINUA');
    expect(classificarTipoUnidade('TON')).toBe('CONTINUA');
    expect(classificarTipoUnidade('BR')).toBe('DISCRETA');
    expect(classificarTipoUnidade('CX')).toBe('DISCRETA');
    expect(classificarTipoUnidade('PC')).toBe('DISCRETA');
    expect(classificarTipoUnidade('UN')).toBe('DISCRETA');
    expect(classificarTipoUnidade('DESCONHECIDA_XYZ')).toBe('DISCRETA');

    // Par 1: M → BR (CONTÍNUA → DISCRETA): Dividir; 60 ÷ 6 = 10.00 BR
    expect(detectarOperacaoConversao('M', 'BR')).toBe('dividir');
    expect(montarPerguntaFatorConversao('M', 'BR', 'dividir')).toBe(
      'Cada Barra (BR) tem quantos Metros (M)?',
    );
    expect(calcularConversaoUnidadeCompraEstoque(60, 6, 'dividir').qtdExata).toBe(10);

    // Par 2: BR → M (DISCRETA → CONTÍNUA): Multiplicar; 10 × 6 = 60.00 M
    expect(detectarOperacaoConversao('BR', 'M')).toBe('multiplicar');
    expect(montarPerguntaFatorConversao('BR', 'M', 'multiplicar')).toBe(
      'Cada Barra (BR) rende quantos Metros (M)?',
    );
    expect(calcularConversaoUnidadeCompraEstoque(10, 6, 'multiplicar').qtdExata).toBe(60);

    // Par 3: CX → UN (DISCRETA → DISCRETA): Multiplicar; 10 × 12 = 120.00 UN
    expect(detectarOperacaoConversao('CX', 'UN')).toBe('multiplicar');
    expect(montarPerguntaFatorConversao('CX', 'UN', 'multiplicar')).toBe(
      'Cada Caixa (CX) contém quantas Unidades (UN)?',
    );
    expect(calcularConversaoUnidadeCompraEstoque(10, 12, 'multiplicar').qtdExata).toBe(120);

    // Par 4: KG → PC (CONTÍNUA → DISCRETA): Dividir; 100 ÷ 5 = 20.00 PC
    expect(detectarOperacaoConversao('KG', 'PC')).toBe('dividir');
    expect(montarPerguntaFatorConversao('KG', 'PC', 'dividir')).toBe(
      'Cada Peça (PC) tem quantos Quilos (KG)?',
    );
    expect(calcularConversaoUnidadeCompraEstoque(100, 5, 'dividir').qtdExata).toBe(20);

    // Par 5: TON → KG (CONTÍNUA → CONTÍNUA): Multiplicar com fator métrico 1000; 2 × 1000 = 2000.00 KG
    expect(detectarOperacaoConversao('TON', 'KG')).toBe('multiplicar');
    expect(sugerirFatorConversaoProduto('TON', 'KG', null)).toMatchObject({
      operacao: 'multiplicar',
      fator: 1000,
    });
    expect(calcularConversaoUnidadeCompraEstoque(2, 1000, 'multiplicar').qtdExata).toBe(2000);

    // UI: NF 162 (item começa em PC) -> mudar origem para M e destino para BR abre em Dividir
    render(
      <CorridaEquivalenciaBloco
        item={itemBase({ id: 181, quantidade_nf: 60, unidade_nf: 'PC' })}
        onChangeCorrida={vi.fn()}
        onChangeLote={vi.fn()}
        onSaveSplits={vi.fn()}
        onSaveEquivalencias={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByTestId('btn-informar-equivalencia-181'));
    fireEvent.change(screen.getByTestId('conv-unidade-nf-181'), { target: { value: 'M' } });
    fireEvent.change(screen.getByTestId('conv-unidade-estoque-181'), { target: { value: 'BR' } });
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '6' } });

    expect(screen.getByTestId('conv-op-dividir-181')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTestId('conv-regra-label-181')).toHaveTextContent(
      'Cada Barra (BR) tem quantos Metros (M)?',
    );
    expect(screen.getByTestId('conv-exemplo-conta-181')).toHaveTextContent(
      'Ex: 60 M ÷ 6 M/Barra = 10 Barras',
    );
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('10.00 BR');
    expect(screen.queryByTestId('conv-hint-operacao-usual-181')).toBeNull();

    // TON → KG na UI pré-preenche fator 1000 e Multiplicar -> 2 × 1000 = 2000.00 KG
    fireEvent.change(screen.getByTestId('conv-qtd-nf-181'), { target: { value: '2' } });
    fireEvent.change(screen.getByTestId('conv-unidade-nf-181'), { target: { value: 'TON' } });
    fireEvent.change(screen.getByTestId('conv-unidade-estoque-181'), { target: { value: 'KG' } });
    expect(screen.getByTestId('conv-op-multiplicar-181')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTestId('conv-fator-181')).toHaveValue(1000);
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('2000.00 KG');

    // BR → M na UI: Multiplicar; 10 × 6 = 60.00 M
    fireEvent.change(screen.getByTestId('conv-qtd-nf-181'), { target: { value: '10' } });
    fireEvent.change(screen.getByTestId('conv-unidade-nf-181'), { target: { value: 'BR' } });
    fireEvent.change(screen.getByTestId('conv-unidade-estoque-181'), { target: { value: 'M' } });
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '6' } });
    expect(screen.getByTestId('conv-op-multiplicar-181')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTestId('conv-regra-label-181')).toHaveTextContent(
      'Cada Barra (BR) rende quantos Metros (M)?',
    );
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('60.00 M');

    // Toggle manual persiste durante a sessão do modal (não reseta ao editar fator/qtd) e exibe hint discreto
    fireEvent.change(screen.getByTestId('conv-unidade-nf-181'), { target: { value: 'M' } });
    fireEvent.change(screen.getByTestId('conv-unidade-estoque-181'), { target: { value: 'BR' } });
    expect(screen.getByTestId('conv-op-dividir-181')).toHaveAttribute('aria-pressed', 'true');

    // Usuário alterna manualmente para Multiplicar
    fireEvent.click(screen.getByTestId('conv-op-multiplicar-181'));
    expect(screen.getByTestId('conv-op-multiplicar-181')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTestId('conv-hint-operacao-usual-181')).toHaveTextContent(
      'Para M → BR o usual é Dividir (÷).',
    );

    // Editar qtd e fator NÃO reseta o toggle manual
    fireEvent.change(screen.getByTestId('conv-qtd-nf-181'), { target: { value: '20' } });
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '3' } });
    expect(screen.getByTestId('conv-op-multiplicar-181')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('60.00 BR');
  });

  it('Bidirecional V4.11: NF 62 M + estoque 10 BR → fator 6.2 calculado; NF 62 + fator 6.2 → 10 BR; sem placeholder "Informe fator"', () => {
    // 1. Solver puro: NF 62 + Estoque 10 → Fator 6.2
    const derivFator = resolverConversaoBidirecional({
      qtdNf: 62,
      fator: 0,
      qtdEstoque: 10,
      operacao: 'dividir',
      campoDerivado: 'fator',
    });
    expect(derivFator.valido).toBe(true);
    expect(derivFator.fator).toBe(6.2);
    expect(derivFator.fatorFormatado).toBe('6.2');
    expect(derivFator.fatorFechaExato).toBe(true);

    // 2. Solver puro: NF 62 + Fator 6.2 → Estoque 10
    const derivEst = resolverConversaoBidirecional({
      qtdNf: 62,
      fator: 6.2,
      qtdEstoque: 0,
      operacao: 'dividir',
      campoDerivado: 'estoque',
    });
    expect(derivEst.valido).toBe(true);
    expect(derivEst.qtdEstoque).toBe(10);
    expect(derivEst.estoqueFracionario).toBe(false);

    // 3. Solver puro: Fator 6.2 + Estoque 10 → NF 62
    const derivNf = resolverConversaoBidirecional({
      qtdNf: 0,
      fator: 6.2,
      qtdEstoque: 10,
      operacao: 'dividir',
      campoDerivado: 'nf',
    });
    expect(derivNf.valido).toBe(true);
    expect(derivNf.qtdNf).toBe(62);

    render(
      <CorridaEquivalenciaBloco
        item={itemBase({ id: 181, quantidade_nf: 62, unidade_nf: 'M' })}
        onChangeCorrida={vi.fn()}
        onChangeLote={vi.fn()}
        onSaveSplits={vi.fn()}
        onSaveEquivalencias={vi.fn()}
      />,
    );

    // Abre modal sem fator -> placeholder "Informe fator" NUNCA aparece; exibe "—"
    fireEvent.click(screen.getByTestId('btn-informar-equivalencia-181'));
    fireEvent.change(screen.getByTestId('conv-unidade-estoque-181'), { target: { value: 'BR' } });
    expect(screen.queryByText(/Informe fator/i)).toBeNull();
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('—');

    // NF 62 M + Estoque 10 BR -> clica no campo de resultado para informar contagem física -> deriva fator 6.2 M/BR (calculado)
    fireEvent.click(screen.getByTestId('conv-output-estoque-181'));
    fireEvent.change(screen.getByTestId('conv-qtd-estoque-181'), { target: { value: '10' } });
    expect(screen.getByTestId('conv-fator-181')).toHaveValue(6.2);
    expect(screen.getByTestId('conv-badge-fator-calculado-181')).toHaveTextContent(
      '6.2 M/BR (calculado)',
    );
    expect(screen.getByTestId('conv-qtd-estoque-181')).toHaveValue(10);
    expect(screen.getByTestId('btn-salvar-equivalencia-181')).not.toBeDisabled();

    // Editar fator derivado (ex.: 6.2 -> 3.1) volta para modo derivado (caixa verde única) e recalcula estoque (62 ÷ 3.1 = 20.00 BR)
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '3.1' } });
    expect(screen.queryByTestId('conv-badge-fator-calculado-181')).toBeNull();
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('20.00 BR');

    // Voltar fator para 6.2 -> 10.00 BR
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '6.2' } });
    expect(screen.getByTestId('conv-output-estoque-181')).toHaveTextContent('10.00 BR');

    // Fração em BR (62 M ÷ 6 = 10.33 BR) é proibida: bloqueia salvar e oferece detalhamento manual
    fireEvent.change(screen.getByTestId('conv-fator-181'), { target: { value: '6' } });
    expect(screen.getByTestId('conv-alerta-fracionario-181')).toBeInTheDocument();
    expect(screen.getByTestId('btn-salvar-equivalencia-181')).toBeDisabled();
  });
});
