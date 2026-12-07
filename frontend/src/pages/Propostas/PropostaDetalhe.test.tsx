import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { Link, MemoryRouter, Route, Routes } from 'react-router-dom';
import PropostaDetalhe from './PropostaDetalhe';
import { propostasService } from '@/services/api/comercial';
import { crmService, type CrmOportunidade } from '@/services/api/crm';
import type { Proposta } from '@/types';
vi.mock('@/services/api/comercial', () => ({ propostasService: { getById: vi.fn() } }));
vi.mock('@/services/api/crm', () => ({ crmService: { oportunidades: { getById: vi.fn() } } }));
vi.mock('../PropostaWorkspace', () => ({
  default: ({ proposta, oportunidadeInicial }: { proposta?: Proposta; oportunidadeInicial?: CrmOportunidade | null }) => (
    <div>
      Formulario {proposta?.id ?? 'novo'}
      {oportunidadeInicial ? ` opp:${oportunidadeInicial.id}:${oportunidadeInicial.titulo}` : ''}
    </div>
  ),
}));
function open(path: string) {
  render(<MemoryRouter initialEntries={[path]}><Link to="/propostas/43">Outra proposta</Link><Link to="/propostas/nova">Nova</Link><Routes>
    <Route path="/propostas/nova" element={<PropostaDetalhe />} />
    <Route path="/propostas/:id" element={<PropostaDetalhe />} />
    <Route path="/propostas" element={<div>Listagem</div>} />
    <Route path="/crm/oportunidades" element={<div>Oportunidades CRM</div>} />
  </Routes></MemoryRouter>);
}
describe('pagina dedicada', () => {
  beforeEach(() => vi.resetAllMocks());
  afterEach(cleanup);
  it('abre nova sem consultar ID', () => {
    open('/propostas/nova');
    expect(screen.getByText('Formulario novo')).toBeInTheDocument();
    expect(propostasService.getById).not.toHaveBeenCalled();
  });
  it('carrega a proposta antes de abrir o formulario', async () => {
    vi.mocked(propostasService.getById).mockResolvedValue({ id: 42 } as Proposta);
    open('/propostas/42');
    expect(screen.getByRole('status')).toBeInTheDocument();
    expect(await screen.findByText('Formulario 42')).toBeInTheDocument();
    expect(propostasService.getById).toHaveBeenCalledWith(42);
  });
  it('bloqueia ID invalido', () => {
    open('/propostas/invalido');
    expect(screen.getByRole('alert')).toBeInTheDocument();
    expect(propostasService.getById).not.toHaveBeenCalled();
    expect(screen.queryByText('Formulario novo')).not.toBeInTheDocument();
  });
  it('permite tentar novamente', async () => {
    vi.mocked(propostasService.getById).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce({ id: 42 } as Proposta);
    open('/propostas/42');
    expect(await screen.findByRole('alert')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Tentar novamente'));
    expect(await screen.findByText('Formulario 42')).toBeInTheDocument();
  });
  it('ignora resposta antiga depois de trocar a rota', async () => {
    let resolveOld!: (proposta: Proposta) => void;
    vi.mocked(propostasService.getById).mockReturnValueOnce(new Promise(resolve => { resolveOld = resolve; }))
      .mockResolvedValueOnce({ id: 43 } as Proposta);
    open('/propostas/42');
    fireEvent.click(screen.getByText('Outra proposta'));
    expect(await screen.findByText('Formulario 43')).toBeInTheDocument();
    resolveOld({ id: 42 } as Proposta);
    await Promise.resolve();
    expect(screen.queryByText('Formulario 42')).not.toBeInTheDocument();
    fireEvent.click(screen.getByText('Nova'));
    expect(screen.getByText('Formulario novo')).toBeInTheDocument();
  });
  it('permite voltar depois de erro', async () => {
    vi.mocked(propostasService.getById).mockRejectedValue(new Error('offline'));
    open('/propostas/42');
    fireEvent.click(await screen.findByText('Voltar para listagem'));
    expect(screen.getByText('Listagem')).toBeInTheDocument();
  });
  it('carrega oportunidade do CRM quando nova proposta recebe ?oportunidade_id=', async () => {
    vi.mocked(crmService.oportunidades.getById).mockResolvedValue({
      id: 15,
      titulo: 'Projeto Válvulas SP',
    } as CrmOportunidade);
    open('/propostas/nova?oportunidade_id=15');
    expect(screen.getByRole('status')).toHaveTextContent('Carregando oportunidade...');
    expect(await screen.findByText('Formulario novo opp:15:Projeto Válvulas SP')).toBeInTheDocument();
    expect(crmService.oportunidades.getById).toHaveBeenCalledWith(15);
    expect(propostasService.getById).not.toHaveBeenCalled();
  });
  it('bloqueia oportunidade_id invalido e permite abrir proposta sem vinculo', () => {
    open('/propostas/nova?oportunidade_id=abc');
    expect(screen.getByRole('alert')).toHaveTextContent('Identificador de oportunidade inválido.');
    expect(crmService.oportunidades.getById).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('Abrir proposta sem vínculo'));
    expect(screen.getByText('Formulario novo')).toBeInTheDocument();
  });
});
