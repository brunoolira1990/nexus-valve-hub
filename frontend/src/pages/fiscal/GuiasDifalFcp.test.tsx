import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import GuiasDifalFcpListaPage from './GuiasDifalFcpListaPage';
import GuiaDifalFcpDetalhePage from './GuiaDifalFcpDetalhePage';
import NFeSaidaGuiasDifalGerarPage from './NFeSaidaGuiasDifalGerarPage';
import { guiasDifalService } from '@/services/api/guiasDifal';

vi.mock('@/services/api/guiasDifal', async (importOriginal) => {
  const original = await importOriginal<typeof import('@/services/api/guiasDifal')>();
  return {
    ...original,
    guiasDifalService: {
      listar: vi.fn(),
      obter: vi.fn(),
      proposta: vi.fn(),
      gerar: vi.fn(),
      registrarDadosPortal: vi.fn(),
      marcarPaga: vi.fn(),
      cancelar: vi.fn(),
      configUfs: vi.fn(),
      baixarPdf: vi.fn(),
      baixarComprovante: vi.fn(),
    },
  };
});

vi.mock('@/components/layout/FormShell', () => ({
  FormShell: ({ titulo, children }: { titulo: string; children: React.ReactNode }) => (
    <div>
      <h1>{titulo}</h1>
      {children}
    </div>
  ),
}));

const guiaDifal = {
  id: 7,
  nfe_saida: 469,
  nfe_numero: '469',
  nfe_chave_acesso: '35261203999200000150550010000004691000004690',
  cliente_nome: 'CONY',
  tipo: 'DIFAL',
  tipo_label: 'DIFAL (ICMS UF destino)',
  uf_destino: 'AL',
  canal: 'DAR_UF',
  canal_label: 'DAR próprio da UF',
  portal_nome: 'SEFAZ-AL — Cobrança DF-e (Portal do Contribuinte)',
  portal_url: 'https://contribuinte.sefaz.al.gov.br/cobrancadfe/#/',
  regime: 'OPERACAO',
  regime_label: 'Por operação (nota a nota)',
  receita_codigo: '13189-0',
  receita_confirmada: true,
  valor: '956.48',
  vencimento: '2026-12-14',
  status: 'GERADA',
  status_label: 'Gerada (aguardando emissão/pagamento)',
  vencida: false,
  numero_guia: '',
  linha_digitavel: '',
  codigo_barras: '',
  emitida_no_portal_em: null,
  tem_pdf_guia: false,
  tem_comprovante: false,
  paga_em: null,
  valor_pago: null,
  titulo_pagar: 99,
  titulo_numero: 'CP-2026-000099',
  snapshot_dados: {
    emitente: {
      razao_social: 'Nexus Válvulas', cnpj: '03.999.200/0001-50',
      ie: '111', uf: 'SP', cidade: 'São Paulo',
    },
    destinatario: {
      razao_social: 'CONY', nome_fantasia: '', cnpj: '55.555.555/0001-55',
      ie: '', uf: 'AL', cidade: 'Maceió',
    },
    nfe: {
      id: 469, numero_interno: 'NF-469', numero_nfe: '469', serie_nfe: '1',
      chave_acesso: '35261203999200000150550010000004691000004690',
      data_emissao: '2026-12-14', valor_total: '10000.00',
      ind_final: '1', ind_ie_dest: '9', ambiente_emissao: 'producao',
      status_emissao_sefaz: 'AUTORIZADA_PRODUCAO',
    },
  },
  observacoes: '',
  cancelada_em: null,
  motivo_cancelamento: '',
  criado_em: '2026-12-14T12:00:00Z',
  atualizado_em: '2026-12-14T12:00:00Z',
};

describe('Guias DIFAL/FCP (Etapa 4)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('lista geral mostra guias e filtra por UF', async () => {
    vi.mocked(guiasDifalService.listar).mockResolvedValue([guiaDifal as never]);
    render(
      <MemoryRouter>
        <GuiasDifalFcpListaPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('DIFAL #7')).toBeTruthy();
    expect(screen.getByText(/13189-0/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText('UF destino'), { target: { value: 'AL' } });
    await waitFor(() =>
      expect(guiasDifalService.listar).toHaveBeenCalledWith(
        expect.objectContaining({ uf: 'AL' }),
      ),
    );
  });

  it('geração AL propõe DAR 13189-0/50068-2 e gera registro + título', async () => {
    vi.mocked(guiasDifalService.proposta).mockResolvedValue({
      nfe_id: 469,
      uf_destino: 'AL',
      config: {
        uf: 'AL', canal: 'DAR_UF',
        portal_nome: 'SEFAZ-AL — Cobrança DF-e (Portal do Contribuinte)',
        portal_url: 'https://contribuinte.sefaz.al.gov.br/cobrancadfe/#/',
        receita_difal_operacao: '13189-0', receita_difal_apuracao: '13190-3',
        receita_fcp_operacao: '50068-2', receita_fcp_apuracao: '50069-0',
        fcp_guia_separada: true, receitas_confirmadas: true,
        observacoes: 'DAR/CB da SEFAZ-AL, uma guia por tributo.',
        fonte: 'Uso real NF-e 469',
      },
      regime: 'OPERACAO',
      valores: { v_icms_uf_dest: '956.48', v_fcp_uf_dest: '65.89', fonte: 'XML_AUTORIZADO' },
      guias_propostas: [
        {
          tipo: 'DIFAL', valor: '956.48', receita_codigo: '13189-0',
          vencimento: '2026-12-14', ja_existe: false, guia_existente_id: null,
        },
        {
          tipo: 'FCP', valor: '65.89', receita_codigo: '50068-2',
          vencimento: '2026-12-14', ja_existe: false, guia_existente_id: null,
        },
      ],
      guias_existentes: [],
      dados_assistidos: guiaDifal.snapshot_dados,
      alertas: [],
      bloqueios: [],
      pode_gerar: true,
    } as never);
    vi.mocked(guiasDifalService.gerar).mockResolvedValue({
      guias: [
        { ...guiaDifal, criada_agora: true },
        { ...guiaDifal, id: 8, tipo: 'FCP', criada_agora: true },
      ],
      alertas: [],
    } as never);

    render(
      <MemoryRouter initialEntries={['/nfe-saida/469/guias-difal-fcp/gerar']}>
        <Routes>
          <Route
            path="/nfe-saida/:id/guias-difal-fcp/gerar"
            element={<NFeSaidaGuiasDifalGerarPage />}
          />
          <Route path="/nfe-saida/:id" element={<p>Página da NF-e</p>} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByDisplayValue('13189-0')).toBeTruthy();
    expect(screen.getByDisplayValue('50068-2')).toBeTruthy();
    fireEvent.click(screen.getByText('Gerar registro + título a pagar'));
    await waitFor(() =>
      expect(guiasDifalService.gerar).toHaveBeenCalledWith(
        expect.objectContaining({
          nfe_saida: 469,
          regime: 'OPERACAO',
          vencimento: '2026-12-14',
        }),
      ),
    );
    expect(await screen.findByText('Página da NF-e')).toBeTruthy();
  });

  it('detalhe da guia mostra dados assistidos e link do portal', async () => {
    vi.mocked(guiasDifalService.obter).mockResolvedValue(guiaDifal as never);
    render(
      <MemoryRouter initialEntries={['/fiscal/guias-difal-fcp/7']}>
        <Routes>
          <Route path="/fiscal/guias-difal-fcp/:id" element={<GuiaDifalFcpDetalhePage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByText(/Guia DIFAL #7/)).toBeTruthy();
    expect(screen.getByText('Abrir portal da UF')).toBeTruthy();
    expect(screen.getByText(/3526120399920000015055001000000469/)).toBeTruthy();
    expect(screen.getAllByText('Marcar como paga').length).toBeGreaterThan(0);
    expect(screen.getByText('Registrar dados da guia')).toBeTruthy();
  });
});
