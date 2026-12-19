import { useNavigate, useParams } from 'react-router-dom';
import { FormShell } from '@/components/layout/FormShell';
import { CertificadoQualidadeWorkspace } from './CertificadoQualidadeWorkspace';

const CertificadoQualidadeDetalhe = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const isEdit = Boolean(id);

  return (
    <FormShell
      titulo={isEdit ? 'Editar certificado de qualidade' : 'Novo certificado de qualidade'}
      subtitulo="Cadastro de certificado de qualidade do cliente, com itens, componentes e rastreabilidade."
      onVoltar={() => navigate('/certificados')}
    >
      <CertificadoQualidadeWorkspace
        certificadoId={id ? Number(id) : null}
        onSaved={() => navigate('/certificados')}
        onCancel={() => navigate('/certificados')}
      />
    </FormShell>
  );
};

export default CertificadoQualidadeDetalhe;
