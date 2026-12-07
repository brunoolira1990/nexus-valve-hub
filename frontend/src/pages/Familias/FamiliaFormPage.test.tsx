import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  familiaVariacoesService,
  familiasProdutoService,
  ncmApiService,
  polegadasService,
  roscasConexaoService,
  schedulesEspessuraService,
} from '@/services/api/produtos';
import { materiaisService } from '@/services/api/materiais';
import type { FamiliaProduto } from '@/types';
import FamiliaFormPage from './FamiliaFormPage';

vi.mock('@/services/api/produtos', () => ({
  familiasProdutoService: {
    getAll: vi.fn(),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    propagarDescricoes: vi.fn(),
  },
  ncmApiService: { search: vi.fn().mockResolvedValue([]) },
  roscasConexaoService: { getAll: vi.fn() },
  schedulesEspessuraService: { getAll: vi.fn() },
  polegadasService: { getAll: vi.fn() },
  familiaVariacoesService: {
    listRoscasPermitidas: vi.fn(),
    listSchedulesPermitidos: vi.fn(),
    listPolegadasPermitidas: vi.fn(),
    addRoscaPermitida: vi.fn(),
    addSchedulePermitido: vi.fn(),
    addPolegadaPermitida: vi.fn(),
    patchRoscaPermitida: vi.fn(),
    patchSchedulePermitido: vi.fn(),
    removeRoscaPermitida: vi.fn(),
    removeSchedulePermitido: vi.fn(),
    removePolegadaPermitida: vi.fn(),
  },
}));

vi.mock('@/services/api/materiais', () => ({
  materiaisService: { getAll: vi.fn() },
}));

/** Família no estado em que a tela a recebe: NCM preenchido e classificação técnica escrita. */
const FAMILIA: Partial<FamiliaProduto> = {
  id: 7,
  codigo_figura: '0007',
  descricao_base: 'VÁLVULA DE ESFERA INOX 316L 2 POL',
  ativo: true,
  tipo_regra_codigo: 'BASE_POLEGADA',
  tipo_dimensional: 'NPS',
  categoria_produto: 'PRODUTO_TECNICO',
  separador_base_medidas: '.',
  ncm_padrao: 55,
  ncm_padrao_info: { id: 55, codigo: '84818011', descricao: 'TORNEIRAS PARA CANAL' },
  unidade_padrao: 'UN',
  unidade_estoque_padrao: 'PC',
  tipo_fisico: 'PECA',
  tipo_controle_unidade: 'PECA',
  tipo_composicao_fisica: 'BARRA_M',
  usa_conversao_dimensional: false,
  controla_composicao_fisica: false,
  exige_certificado_qualidade: false,
  tipo_peca: 'Válvula',
  material_vedacao: 'PTFE',
  norma_base: 'ANSI B16.34',
  pressao_base: '150 lbs',
  conexao_base: 'Solda BW',
};

function renderEdicao() {
  return render(
    <MemoryRouter initialEntries={['/familias/7/editar']}>
      <Routes>
        <Route path="/familias/:id/editar" element={<FamiliaFormPage />} />
        <Route path="/familias/nova" element={<FamiliaFormPage />} />
        <Route path="/familias" element={<div>listagem</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

function renderNova() {
  return render(
    <MemoryRouter initialEntries={['/familias/nova']}>
      <Routes>
        <Route path="/familias/nova" element={<FamiliaFormPage />} />
        <Route path="/familias/:id/editar" element={<div>edicao familia</div>} />
        <Route path="/familias" element={<div>listagem</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

/**
 * A tela tem dois botões "Salvar" desde o rodapé mobile do FormShell (Sprint 3.16): um no
 * cabeçalho, outro no rodapé. Os cliques deste arquivo miram sempre o do cabeçalho, que é o
 * botão que já existia no piloto — o rodapé é coberto pelos testes próprios do FormShell.
 */
function salvarDoCabecalho() {
  return within(screen.getByTestId('form-shell-header')).getByRole('button', { name: /^Salvar$/ });
}

describe('FamiliaFormPage (redesenho Sprint 3.7)', () => {
  beforeEach(() => {
    // Os mocks são compartilhados entre os testes do arquivo: sem limpar, a contagem de
    // chamadas de um teste vaza para o próximo e o teste do NCM veria o update anterior.
    vi.clearAllMocks();
    vi.mocked(ncmApiService.search).mockResolvedValue([]);
    vi.mocked(materiaisService.getAll).mockResolvedValue([] as never);
    vi.mocked(roscasConexaoService.getAll).mockResolvedValue([] as never);
    vi.mocked(schedulesEspessuraService.getAll).mockResolvedValue([] as never);
    vi.mocked(polegadasService.getAll).mockResolvedValue([] as never);
    vi.mocked(familiaVariacoesService.listRoscasPermitidas).mockResolvedValue([]);
    vi.mocked(familiaVariacoesService.listSchedulesPermitidos).mockResolvedValue([]);
    vi.mocked(familiaVariacoesService.listPolegadasPermitidas).mockResolvedValue([]);
    vi.mocked(familiasProdutoService.getAll).mockResolvedValue([]);
    vi.mocked(familiasProdutoService.update).mockResolvedValue(FAMILIA as FamiliaProduto);
    vi.mocked(familiasProdutoService.getById).mockResolvedValue(FAMILIA as FamiliaProduto);
  });

  it('reutiliza ConversaoMedidasBlock escondendo fatores até a conversão ligar', async () => {
    renderEdicao();
    await screen.findByDisplayValue('0007');

    expect(screen.queryByText('Peso por peça (kg)')).toBeNull();

    fireEvent.click(screen.getByLabelText(/Usa conversão dimensional\?/i));

    expect(screen.getByText('Peso por peça (kg)')).toBeInTheDocument();
    expect(screen.getByText('4. Prévia')).toBeInTheDocument();
  });

  it('removeu o campo morto: unidade padrão não aparece e não vai no payload', async () => {
    renderEdicao();
    await screen.findByDisplayValue('0007');
    expect(screen.queryByText('Unidade padrão')).toBeNull();

    fireEvent.click(salvarDoCabecalho());

    const [, payload] = await waitFor(() => {
      expect(familiasProdutoService.update).toHaveBeenCalled();
      return vi.mocked(familiasProdutoService.update).mock.calls[0];
    });
    expect(payload).not.toHaveProperty('unidade_padrao');
  });

  it('grava a classificação técnica herdada (norma, pressão e conexão)', async () => {
    renderEdicao();
    await screen.findByDisplayValue('ANSI B16.34');

    fireEvent.click(salvarDoCabecalho());

    const [, payload] = await waitFor(() => {
      expect(familiasProdutoService.update).toHaveBeenCalled();
      return vi.mocked(familiasProdutoService.update).mock.calls[0];
    });
    expect(payload).toMatchObject({
      ncm_padrao: 55,
      norma_base: 'ANSI B16.34',
      pressao_base: '150 lbs',
      conexao_base: 'Solda BW',
      tipo_peca: 'Válvula',
      material_vedacao: 'PTFE',
    });
  });

  it('bloqueia o salvar quando a família não tem NCM', async () => {
    vi.mocked(familiasProdutoService.getById).mockResolvedValue({
      ...FAMILIA,
      ncm_padrao: null,
      ncm_padrao_info: null,
    } as FamiliaProduto);

    renderEdicao();
    await screen.findByDisplayValue('0007');

    fireEvent.click(salvarDoCabecalho());

    const alerta = await screen.findByRole('alert');
    expect(alerta).toHaveTextContent('NCM é obrigatório para esta família.');
    expect(familiasProdutoService.update).not.toHaveBeenCalled();
  });

  it('o domínio perdeu o botão próprio e é salvo pelo Salvar da tela', async () => {
    renderEdicao();
    await screen.findByDisplayValue('0007');

    expect(screen.queryByRole('button', { name: /Salvar domínio/ })).toBeNull();
    expect(screen.getByText('Medidas, roscas e espessuras desta família')).toBeInTheDocument();
    expect(screen.getByText(/salvas junto com a família/)).toBeInTheDocument();
  });

  it('exibe prévia de divergências e confirma propagação explícita das descrições dos SKUs', async () => {
    vi.mocked(familiasProdutoService.propagarDescricoes)
      .mockResolvedValueOnce({
        familia_id: 7,
        codigo_figura: '0007',
        descricao_base: 'NIPLE REDUCAO',
        molde_base_resolvido: 'NIPLE REDUCAO ACO INOX 316 3000#',
        confirmado: false,
        aplicado: false,
        total_skus: 2,
        total_divergentes: 1,
        total_bloqueados_120: 0,
        atualizados: 0,
        itens: [],
        divergentes: [
          {
            produto_id: 101,
            sku: '0007N.0604',
            descricao_atual: 'NIPEL REDUCAO ANTIGO 1 X 1/2',
            descricao_sugerida: 'NIPLE REDUCAO ACO INOX 316 3000# NPT 1" X 1/2"',
            diverge: true,
            tamanho: 46,
            limite: 120,
            contagem: '46/120',
            status_xprod: 'ok',
            excede_limite_xprod: false,
            alerta_xprod: '',
          },
        ],
      })
      .mockResolvedValueOnce({
        familia_id: 7,
        codigo_figura: '0007',
        descricao_base: 'NIPLE REDUCAO',
        molde_base_resolvido: 'NIPLE REDUCAO ACO INOX 316 3000#',
        confirmado: true,
        aplicado: true,
        total_skus: 2,
        total_divergentes: 1,
        total_bloqueados_120: 0,
        atualizados: 1,
        itens: [],
        divergentes: [],
      })
      .mockResolvedValueOnce({
        familia_id: 7,
        codigo_figura: '0007',
        descricao_base: 'NIPLE REDUCAO',
        molde_base_resolvido: 'NIPLE REDUCAO ACO INOX 316 3000#',
        confirmado: false,
        aplicado: false,
        total_skus: 2,
        total_divergentes: 0,
        total_bloqueados_120: 0,
        atualizados: 0,
        itens: [],
        divergentes: [],
      });

    renderEdicao();
    await screen.findByDisplayValue('0007');

    fireEvent.click(screen.getByRole('button', { name: /Atualizar descrições dos SKUs/ }));

    expect(await screen.findByText('0007N.0604')).toBeInTheDocument();
    expect(screen.getByText('NIPEL REDUCAO ANTIGO 1 X 1/2')).toBeInTheDocument();
    expect(screen.getByText('NIPLE REDUCAO ACO INOX 316 3000# NPT 1" X 1/2"')).toBeInTheDocument();
    expect(familiasProdutoService.propagarDescricoes).toHaveBeenCalledWith(7, false);

    fireEvent.click(screen.getByRole('button', { name: /Confirmar atualização \(1\)/ }));

    await waitFor(() => {
      expect(familiasProdutoService.propagarDescricoes).toHaveBeenCalledWith(7, true);
    });
    expect(await screen.findByText(/já estão alinhados ao molde atual/)).toBeInTheDocument();
  });

  it('sugere regra de dois schedules para niple de redução sem exigir complemento técnico', async () => {
    renderEdicao();
    await screen.findByDisplayValue('0007');

    expect(screen.getByTestId('familia-codigo-resumo')).toHaveTextContent('0007.06');

    const descInput = screen.getByDisplayValue('VÁLVULA DE ESFERA INOX 316L 2 POL');
    fireEvent.change(descInput, {
      target: {
        value:
          'NIPLE REDUÇÃO EXENTRICO AÇO CARBONO FORJADO,ESTREMIDADE MAIOR CHANFRADA SCH40, ESTREMIDADE MENOR PLANA/LISA PREPARADO PARA ENCAIXE SOLDA SCH80 Ø2"X Ø1.1/2"',
      },
    });
    fireEvent.click(screen.getByRole('button', { name: /Sugerir configuração pela descrição/ }));

    expect(screen.getByTestId('familia-codigo-resumo')).toHaveTextContent('000740X80.0908');
    expect(screen.getByTestId('familia-codigo-resumo')).toHaveTextContent(
      'Schedule maior (extremidade principal)',
    );
    expect(screen.getByTestId('familia-codigo-resumo')).toHaveTextContent(
      'Schedule menor (extremidade secundária)',
    );

    fireEvent.click(salvarDoCabecalho());

    const [, payload] = await waitFor(() => {
      expect(familiasProdutoService.update).toHaveBeenCalled();
      return vi.mocked(familiasProdutoService.update).mock.calls[0];
    });
    expect(payload).toMatchObject({
      tipo_dimensional: 'REDUCAO_NPS',
      tipo_regra_codigo: 'BASE_DOIS_SCHEDULES_DUAS_POLEGADAS',
      complemento_descricao_padrao: '',
    });
  });

  it('mostra o aviso quando a regra usa medidas e nenhuma está marcada', async () => {
    renderEdicao();
    await screen.findByDisplayValue('0007');

    expect(
      await screen.findByText(/A regra do código desta família usa rosca, espessura/),
    ).toBeInTheDocument();
  });

  it('destaca o NCM obrigatório no card Identificação, ajusta maxLength do banco e exibe prévia na Classificação técnica', async () => {
    renderEdicao();
    await screen.findByDisplayValue('0007');

    expect(screen.getByTestId('familia-ncm-destaque')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Fiscal' })).toBeNull();
    expect(screen.getByTestId('familia-molde-preview-classificacao')).toBeInTheDocument();

    expect(screen.getByDisplayValue('ANSI B16.34')).toHaveAttribute('maxLength', '128');
    expect(screen.getByDisplayValue('150 lbs')).toHaveAttribute('maxLength', '64');
    expect(screen.getByDisplayValue('Solda BW')).toHaveAttribute('maxLength', '128');
  });

  it('alerta duplicidade antecipada (sem acento) com link e suporta código manual na criação', async () => {
    vi.mocked(familiasProdutoService.getAll).mockResolvedValue([
      {
        ...(FAMILIA as FamiliaProduto),
        id: 42,
        codigo_figura: '0114',
        descricao_base: 'REDUCAO EXCENTRICA ACO CARBONO',
        tipo_regra_codigo: 'BASE_SCHEDULE_DUAS_POLEGADAS',
      },
    ]);

    renderNova();

    const descInput = await screen.findByPlaceholderText(/Válvula de esfera/i);
    fireEvent.change(descInput, { target: { value: 'Redução Excêntrica Aço Carbono' } });

    const alertaDup = await screen.findByTestId('familia-duplicidade-alerta');
    expect(alertaDup).toHaveTextContent('0114');
    const linkExistente = within(alertaDup).getByRole('link', { name: /Abrir família existente/i });
    expect(linkExistente).toHaveAttribute('href', '/familias/42/editar');

    // Modo manual com código já cadastrado exibe aviso com link
    fireEvent.click(screen.getByLabelText('Informar manualmente'));
    const codInput = screen.getByPlaceholderText(/0023OD ou FLEG01/i);
    fireEvent.change(codInput, { target: { value: '0114' } });
    expect(screen.getByText(/Código já cadastrado/i)).toBeInTheDocument();
  });

  it('exibe complemento_atual e complemento_sugerido (infAdProd) na prévia de propagação', async () => {
    vi.mocked(familiasProdutoService.propagarDescricoes).mockResolvedValueOnce({
      familia_id: 7,
      codigo_figura: '0007',
      descricao_base: 'CURVA 90 ACO CARBONO',
      molde_base_resolvido: 'CURVA 90 ACO CARBONO',
      confirmado: false,
      aplicado: false,
      total_skus: 1,
      total_divergentes: 1,
      total_bloqueados_120: 0,
      atualizados: 0,
      itens: [],
      divergentes: [
        {
          produto_id: 202,
          sku: '0007.06',
          descricao_atual: 'CURVA 90 ACO CARBONO 1"',
          descricao_sugerida: 'CURVA 90 ACO CARBONO 1"',
          complemento_atual: '',
          complemento_sugerido: 'EXTREMIDADES CHANFRADAS CONFORME ASME B16.25',
          diverge_descricao: false,
          diverge_complemento: true,
          diverge: true,
          tamanho: 23,
          limite: 120,
          contagem: '23/120',
          status_xprod: 'ok',
          excede_limite_xprod: false,
          alerta_xprod: '',
        },
      ],
    });

    renderEdicao();
    await screen.findByDisplayValue('0007');

    fireEvent.click(screen.getByRole('button', { name: /Atualizar descrições dos SKUs/ }));

    expect(await screen.findByText('0007.06')).toBeInTheDocument();
    expect(screen.getByText(/EXTREMIDADES CHANFRADAS CONFORME ASME B16\.25/)).toBeInTheDocument();
    expect(screen.getByText(/\(44\/500\)/)).toBeInTheDocument();
  });
});
