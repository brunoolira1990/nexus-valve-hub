import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import PropostaWorkspace from '../PropostaWorkspace';
import { propostasService } from '@/services/api/comercial';
import { crmService, type CrmOportunidade } from '@/services/api/crm';
import type { Proposta } from '@/types';

export default function PropostaDetalhe() {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [searchParams] = useSearchParams();
  const rawOportunidadeId = searchParams.get('oportunidade_id');
  const clienteInicialId = Number(searchParams.get('cliente_id')) || null;
  const isNovo = id === undefined || id === 'nova';

  const [result, setResult] = useState<{ id: string; proposta?: Proposta; error?: string } | null>(null);
  const [oppResult, setOppResult] = useState<{
    oportunidadeId: string;
    oportunidade?: CrmOportunidade;
    error?: string;
  } | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (isNovo || id === undefined) return;
    let active = true;
    if (!/^[1-9]\d*$/.test(id) || !Number.isSafeInteger(Number(id))) {
      setResult({ id, error: 'Identificador de proposta inválido.' });
      return;
    }
    setResult(null);
    propostasService.getById(Number(id)).then(
      proposta => { if (active) setResult({ id, proposta }); },
      () => { if (active) setResult({ id, error: 'Não foi possível carregar a proposta.' }); },
    );
    return () => { active = false; };
  }, [id, isNovo, attempt]);

  useEffect(() => {
    if (!isNovo || rawOportunidadeId === null || rawOportunidadeId === '') return;
    let active = true;
    if (!/^[1-9]\d*$/.test(rawOportunidadeId) || !Number.isSafeInteger(Number(rawOportunidadeId))) {
      setOppResult({ oportunidadeId: rawOportunidadeId, error: 'Identificador de oportunidade inválido.' });
      return;
    }
    setOppResult(null);
    crmService.oportunidades.getById(Number(rawOportunidadeId)).then(
      oportunidade => { if (active) setOppResult({ oportunidadeId: rawOportunidadeId, oportunidade }); },
      () => { if (active) setOppResult({ oportunidadeId: rawOportunidadeId, error: 'Não foi possível carregar a oportunidade do relacionamento com clientes.' }); },
    );
    return () => { active = false; };
  }, [isNovo, rawOportunidadeId, attempt]);

  if (isNovo) {
    if (rawOportunidadeId !== null && rawOportunidadeId !== '') {
      if (!oppResult || oppResult.oportunidadeId !== rawOportunidadeId) {
        return <p role="status">Carregando oportunidade...</p>;
      }
      if (oppResult.error) {
        return (
          <div className="space-y-4">
            <p role="alert">{oppResult.error}</p>
            <div className="flex flex-wrap gap-2">
              <button className="erp-btn-outline" onClick={() => setAttempt(n => n + 1)}>Tentar novamente</button>
              <Link to="/propostas/nova" className="erp-btn-outline">Abrir proposta sem vínculo</Link>
              <Link to="/crm/oportunidades" className="erp-btn-outline">Voltar para oportunidades</Link>
            </div>
          </div>
        );
      }
      return (
        <PropostaWorkspace
          key={`nova-opp-${rawOportunidadeId}`}
          proposta={null}
          oportunidadeInicial={oppResult.oportunidade ?? null}
          onClose={() => navigate('/propostas')}
        />
      );
    }
    return <PropostaWorkspace key="nova" proposta={null} clienteInicialId={clienteInicialId} onClose={() => navigate('/propostas')} />;
  }

  if (!result || result.id !== id) return <p role="status">Carregando proposta...</p>;
  if (result.error) return (
    <div className="space-y-4">
      <p role="alert">{result.error}</p>
      <button className="erp-btn-outline" onClick={() => setAttempt(n => n + 1)}>Tentar novamente</button>
      <Link to="/propostas" className="erp-btn-outline">Voltar para listagem</Link>
    </div>
  );
  return <PropostaWorkspace key={id} proposta={result.proposta ?? null} onClose={() => navigate('/propostas')} />;
}
