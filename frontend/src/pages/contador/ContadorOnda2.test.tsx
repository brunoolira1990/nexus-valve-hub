import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ContadorPainelPage from './ContadorPainelPage';
import ContadorPacotePage from './ContadorPacotePage';
import ContadorChecklistPage from './ContadorChecklistPage';
import ContadorHistoricoPage from './ContadorHistoricoPage';
import { contadorService } from '@/services/api/contador';

vi.mock('@/services/api/contador', () => ({
  contadorService: {
    painel: vi.fn(),
    pacoteResumo: vi.fn(),
    baixarPacote: vi.fn(),
    exportarXmls: vi.fn(),
    checklist: vi.fn(),
    atualizarChecklistItem: vi.fn(),
    historico: vi.fn(),
    registrarEnvio: vi.fn(),
  },
  salvarBlob: vi.fn(),
}));

const empresa = {
  id: 1,
  razao_social: 'Nexus Válvulas',
  nome_fantasia: 'Nexus',
  cnpj_mascarado: '03.***.***/0001-50',
  sufixo_cnpj: '0001',
  eh_matriz: true,
  eh_filial: false,
  empresa_pai_id: null,
  uf: 'SP',
  regime_tributario: 'PRESUMIDO',
  certificado_validade: null,
};

const painel = {
  competencia: '2026-11',
  ano: 2026,
  mes: 11,
  modo_escopo: 'empresa',
  empresas: [
    {
      ...empresa,
      documentos: {
        total_arquivos: 12,
        sem_xml: 1,
        valor_total: '50000.00',
        por_tipo: { nfe_saida: { arquivos: 10, sem_xml: 1 } },
      },
      checklist: { total: 10, concluidos: 4 },
      apuracao_status: 'ABERTA',
      periodo_contabil: 'ABERTO',
    },
  ],
  kpis: {
    empresas: 1,
    documentos: 12,
    sem_xml: 1,
    pendencias: 2,
    pendencias_criticas: 1,
    checklist_total: 10,
    checklist_concluidos: 4,
    valor_documentos: '50000.00',
  },
  pendencias: [
    {
      empresa_id: 1,
      empresa_nome: 'Nexus Válvulas',
      tipo: 'SEM_XML',
      titulo: '1 documento(s) autorizado(s) sem XML',
      detalhe: 'Não entram no pacote até o XML ser armazenado.',
      severidade: 'erro' as const,
      rota: '/contador/pacote-fechamento',
    },
  ],
  ultimos_registros: [],
};

const pacoteResumo = {
  competencia: '2026-11',
  ano: 2026,
  mes: 11,
  modo_escopo: 'empresa',
  empresas: [
    {
      empresa,
      total_arquivos: 12,
      sem_xml: 1,
      valor_total: '50000.00',
      por_tipo: { nfe_saida: { arquivos: 10, sem_xml: 1 } },
    },
  ],
  total_arquivos_xml: 12,
  sem_xml: 1,
  faltantes: [
    {
      empresa_id: 1,
      empresa_nome: 'Nexus Válvulas',
      tipo: 'nfe_saida',
      numero: '901',
      motivo: 'NF-e autorizada sem XML armazenado',
      data: '2026-11-10',
      valor: '500.00',
    },
  ],
};

const checklist = {
  competencia: '2026-11',
  ano: 2026,
  mes: 11,
  modo_escopo: 'empresa',
  empresas: [empresa],
  itens: [
    {
      id: 7,
      empresa_id: 1,
      empresa_nome: 'Nexus Válvulas',
      ano: 2026,
      mes: 11,
      competencia: '2026-11',
      codigo: 'xml-saida',
      titulo: 'XMLs de NF-e de saída conferidos',
      descricao: 'Autorizadas em produção do mês.',
      categoria: 'DOCUMENTOS',
      categoria_label: 'Documentos',
      responsavel: 'INTERNO',
      responsavel_label: 'Interno',
      prazo: '2026-12-05',
      vencido: false,
      status: 'PENDENTE',
      status_label: 'Pendente',
      observacao: '',
      concluido_em: null,
      concluido_por_nome: '',
    },
  ],
  obrigacoes_sped: [
    {
      id: 3,
      empresa_id: 1,
      empresa_nome: 'Nexus Válvulas',
      tipo: 'EFD_ICMS_IPI',
      tipo_label: 'EFD ICMS/IPI',
      competencia: '2026-11',
      status: 'PENDENTE',
      status_label: 'Pendente',
      prazo: '2026-12-25',
      vencido: false,
      arquivo_nome: '',
      linhas: 0,
      rota: '/contabil/sped',
    },
  ],
};

const historico = {
  count: 1,
  results: [
    {
      id: 1,
      tipo: 'PACOTE_FECHAMENTO',
      tipo_label: 'Pacote de fechamento',
      canal: 'DOWNLOAD',
      canal_label: 'Download',
      empresa_id: 1,
      empresa_nome: 'Nexus Válvulas',
      empresas_ids: [1],
      competencia: '2026-11',
      periodo_inicio: '2026-11-01',
      periodo_fim: '2026-11-30',
      nome_arquivo: 'fechamento-2026-11.zip',
      tamanho_bytes: 2048,
      total_arquivos: 20,
      sha256: 'abcdef1234567890',
      destinatario: '',
      observacao: '',
      usuario_nome: 'Bruno',
      criado_em: '2026-12-05T10:00:00-03:00',
    },
  ],
};

describe('Contador redesenho Onda 2', () => {
  beforeEach(() => {
    vi.mocked(contadorService.painel).mockResolvedValue(painel);
    vi.mocked(contadorService.pacoteResumo).mockResolvedValue(pacoteResumo);
    vi.mocked(contadorService.checklist).mockResolvedValue(checklist);
    vi.mocked(contadorService.historico).mockResolvedValue(historico);
    vi.mocked(contadorService.atualizarChecklistItem).mockResolvedValue({
      ...checklist.itens[0],
      status: 'CONCLUIDO',
      status_label: 'Concluído',
      concluido_em: '2026-12-25T10:00:00-03:00',
      concluido_por_nome: 'Bruno',
    });
    vi.mocked(contadorService.registrarEnvio).mockResolvedValue({
      ...historico.results[0],
      id: 2,
      tipo: 'ENVIO_MANUAL',
      tipo_label: 'Envio manual',
      canal: 'EMAIL',
      canal_label: 'E-mail',
    });
  });

  it('painel mostra KPIs, empresas e pendências', async () => {
    render(
      <MemoryRouter>
        <ContadorPainelPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Painel do Contador')).toBeTruthy();
    expect(await screen.findByText('Autorizados sem XML')).toBeTruthy();
    expect(await screen.findByText(/1 documento\(s\) autorizado\(s\) sem XML/)).toBeTruthy();
    expect(screen.getByText('03.***.***/0001-50 · Matriz · SP')).toBeTruthy();
  });

  it('pacote mostra prévia, faltantes e exportação por período', async () => {
    render(
      <MemoryRouter>
        <ContadorPacotePage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Pacote de fechamento')).toBeTruthy();
    expect(await screen.findByText(/NF-e saída nº 901/)).toBeTruthy();
    expect(screen.getByText('Exportar XMLs por período')).toBeTruthy();
    expect(screen.getByText('NFS-e')).toBeTruthy();
  });

  it('checklist integra SPED e altera status', async () => {
    render(
      <MemoryRouter>
        <ContadorChecklistPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Lista de conferência do fechamento')).toBeTruthy();
    expect(await screen.findByText(/EFD ICMS\/IPI · 2026-11/)).toBeTruthy();
    const select = screen.getByLabelText(
      'Alterar status de XMLs de NF-e de saída conferidos',
    );
    fireEvent.change(select, { target: { value: 'CONCLUIDO' } });
    await waitFor(() =>
      expect(contadorService.atualizarChecklistItem).toHaveBeenCalledWith(7, {
        status: 'CONCLUIDO',
      }),
    );
  });

  it('histórico lista registros e registra envio', async () => {
    render(
      <MemoryRouter>
        <ContadorHistoricoPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Histórico do contador')).toBeTruthy();
    expect(await screen.findByText(/fechamento-2026-11\.zip/)).toBeTruthy();
    // formulário recolhido: primeiro clique abre, segundo registra
    fireEvent.click(screen.getByRole('button', { name: 'Registrar envio' }));
    const botoesRegistrar = screen.getAllByRole('button', { name: 'Registrar envio' });
    fireEvent.click(botoesRegistrar[botoesRegistrar.length - 1]);
    await waitFor(() =>
      expect(contadorService.registrarEnvio).toHaveBeenCalled(),
    );
    expect(await screen.findByText('Envio registrado no histórico.')).toBeTruthy();
  });
});
