import { useNavigate, useParams } from 'react-router-dom';
import { FormShell } from '@/components/layout/FormShell';
import { CertificadoFornecedorWorkspace } from './CertificadoFornecedorWorkspace';

const CertificadoFornecedorDetalhe = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isEdit = Boolean(id);

  return (
    <FormShell
      titulo={isEdit ? 'Editar certificado de fornecedor' : 'Novo certificado de fornecedor'}
      subtitulo="Cadastro de certificado recebido de fornecedor, com itens, corridas adicionais e dados técnicos."
      onVoltar={() => navigate('/certificados-fornecedor')}
    >
      <CertificadoFornecedorWorkspace
        certificadoId={id ? Number(id) : null}
        onSaved={() => navigate('/certificados-fornecedor')}
        onCancel={() => navigate('/certificados-fornecedor')}
      />
    </FormShell>
  );
};

export default CertificadoFornecedorDetalhe;
