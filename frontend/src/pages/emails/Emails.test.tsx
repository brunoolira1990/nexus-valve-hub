import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import EmailsPage from './EmailsPage';
import MinhasCaixasPage from './MinhasCaixasPage';
import AdminEmailsPage from './AdminEmailsPage';
import { emailsService } from '@/services/api/emails';

vi.mock('@/services/api/emails', () => ({
  emailsService: {
    resumo: vi.fn(),
    minhasCaixas: vi.fn(),
    criarCaixa: vi.fn(),
    atualizarCaixa: vi.fn(),
    apagarCaixa: vi.fn(),
    testarCaixa: vi.fn(),
    pastas: vi.fn(),
    mensagens: vi.fn(),
    mensagem: vi.fn(),
    baixarAnexo: vi.fn(),
    acaoMensagem: vi.fn(),
    enviar: vi.fn(),
    salvarRascunho: vi.fn(),
    adminStatus: vi.fn(),
    adminCaixas: vi.fn(),
    adminCriarCaixa: vi.fn(),
    adminTrocarSenha: vi.fn(),
    adminApagarCaixa: vi.fn(),
    adminRedirecionamentos: vi.fn(),
    adminSalvarRedirecionamento: vi.fn(),
    adminApagarRedirecionamento: vi.fn(),
  },
}));

vi.mock('@/services/api/empresas', () => ({
  empresasService: {
    getAll: vi.fn().mockResolvedValue([
      { id: 1, razao_social: 'Nexus Válvulas', nome_fantasia: 'Nexus' },
    ]),
  },
}));

const caixa = {
  id: 1,
  empresa: 1,
  empresa_nome: 'Nexus',
  endereco: 'fiscal01@nexusvalvulas.com.br',
  nome_exibicao: 'Bruno',
  login: '',
  tem_senha: true,
  imap_host: 'mail.nexusvalvulas.com.br',
  imap_porta: 993,
  imap_ssl: true,
  smtp_host: 'mail.nexusvalvulas.com.br',
  smtp_porta: 587,
  smtp_starttls: true,
  smtp_ssl: false,
  assinatura_texto: 'Bruno Prado de Lira',
  assinatura_html: '',
  cor: '#1F3552',
  padrao: true,
  ativa: true,
  dominio: 'nexusvalvulas.com.br',
  ultimo_teste_em: null,
  ultimo_teste_ok: true,
  ultimo_teste_mensagem: 'ok',
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(emailsService.minhasCaixas).mockResolvedValue([caixa]);
  vi.mocked(emailsService.resumo).mockResolvedValue({
    caixas: 1, caixas_ativas: 1, sem_senha: 0, teste_falhou: 0,
    empresas: 1, admin_servidor: true,
    helper: { configurado: false, online: false },
  });
  vi.mocked(emailsService.mensagens).mockResolvedValue({
    total: 1,
    erros: [],
    unificada: true,
    mensagens: [{
      caixa_id: 1,
      caixa_endereco: caixa.endereco,
      caixa_cor: '#1F3552',
      empresa_id: 1,
      pasta: 'INBOX',
      uid: '10',
      assunto: 'Cotação de válvulas',
      remetente: { nome: 'Cliente Exemplo', endereco: 'cliente@exemplo.com.br' },
      destinatarios: [{ nome: '', endereco: caixa.endereco }],
      data: '2026-12-25T10:00:00-03:00',
      trecho: 'Segue a solicitação…',
      lida: false,
      estrela: false,
      respondida: false,
      anexos: 1,
      message_id: '<1@exemplo>',
    }],
  });
});

describe('Módulo de E-mails', () => {
  it('caixa unificada lista mensagens de todas as contas', async () => {
    render(
      <MemoryRouter>
        <EmailsPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('Cotação de válvulas')).toBeTruthy();
    expect(screen.getByText('Todas as contas')).toBeTruthy();
    expect(screen.getByText('Novo e-mail')).toBeTruthy();
  });

  it('minhas caixas mostra assinatura e conexão ok', async () => {
    render(
      <MemoryRouter>
        <MinhasCaixasPage />
      </MemoryRouter>,
    );
    expect(await screen.findByText('fiscal01@nexusvalvulas.com.br')).toBeTruthy();
    expect(screen.getByText(/senha cadastrada · com assinatura/)).toBeTruthy();
    expect(screen.getByText(/conexão ok/)).toBeTruthy();
  });

  it('admin sem helper explica o estado sem fingir', async () => {
    vi.mocked(emailsService.adminStatus).mockResolvedValue({
      configurado: false, online: false,
    });
    render(
      <MemoryRouter>
        <AdminEmailsPage />
      </MemoryRouter>,
    );
    await waitFor(() => {
      expect(screen.getByText(/Administração de caixas ainda não liberada/)).toBeTruthy();
    });
  });
});
