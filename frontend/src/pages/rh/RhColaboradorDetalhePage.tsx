import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Pencil, Receipt, Ban } from 'lucide-react';
import { PageHeader } from '@/components/PageHeader';
import { NexusButton } from '@/components/nexus';
import { StatusBadge } from '@/components/nexus/StatusBadge';
import { FormField } from '@/components/nexus/FormField';
import { DateInput, NumberInput, SelectInput, TextInput } from '@/components/nexus/inputs';
import { CadastroAvatar } from '@/components/cadastros/CadastroResumo';
import { DedicatedSection } from '@/components/pattern/DedicatedSection';
import { EmptyState, ErrorState, LoadingState } from '@/components/pattern/PageStates';
import { rhService } from '@/services/api/rh';
import {
  BannerErro,
  BannerSucesso,
  CampoDetalhe,
  SecaoCard,
  competenciaAtual,
  dataBr,
  mensagemErro,
  moeda,
  numero,
  rotulo,
  useDados,
} from './rhShared';

const TIPOS_RESCISAO = ['SEM_JUSTA_CAUSA', 'COM_JUSTA_CAUSA', 'PEDIDO_DEMISSAO', 'ACORDO', 'TERMINO_CONTRATO'];

/** Detalhe 360 do vínculo: dados, saldo de férias, banco de horas,
 * benefícios e desligamento em seção dedicada (sem modal). */
export default function RhColaboradorDetalhePage() {
  const { id } = useParams();
  const vinculoId = Number(id);
  const navigate = useNavigate();
  const { ano, mes } = competenciaAtual();
  const [desligando, setDesligando] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [erroAcao, setErroAcao] = useState<string | null>(null);
  const [salvando, setSalvando] = useState(false);
  const [formDesligar, setFormDesligar] = useState({
    data_demissao: '',
    motivo_demissao: '',
    tipo_rescisao: 'SEM_JUSTA_CAUSA',
    aviso_previo_dias: '30',
  });

  const vinculo = useDados(() => rhService.obterVinculo(vinculoId), [vinculoId]);
  const saldoFerias = useDados(() => rhService.saldoFerias(vinculoId).catch(() => null), [vinculoId]);
  const bancoHoras = useDados(() => rhService.bancoHoras(vinculoId, ano, mes).catch(() => null), [vinculoId, ano, mes]);
  const beneficios = useDados(
    async () => {
      const pagina = await rhService.listarBeneficios({ page_size: 100 }).catch(() => null);
      return (pagina?.results || []).filter((b) => b.vinculo === vinculoId);
    },
    [vinculoId],
  );

  const v = vinculo.dados;

  const desligar = async (event: FormEvent) => {
    event.preventDefault();
    setErroAcao(null);
    if (!formDesligar.data_demissao) return setErroAcao('Informe a data do desligamento.');
    setSalvando(true);
    try {
      await rhService.desligarVinculo(vinculoId, {
        data_demissao: formDesligar.data_demissao,
        motivo_demissao: formDesligar.motivo_demissao.trim(),
        tipo_rescisao: formDesligar.tipo_rescisao,
        aviso_previo_dias: Number(formDesligar.aviso_previo_dias || 0),
      });
      setDesligando(false);
      setAviso('Vínculo desligado. Gere a folha de rescisão em Folhas para calcular as verbas.');
      await vinculo.recarregar();
    } catch (err) {
      setErroAcao(mensagemErro(err, 'Não foi possível desligar o vínculo.'));
    } finally {
      setSalvando(false);
    }
  };

  if (vinculo.carregando && !v) return <LoadingState variant="page" message="Carregando colaborador…" />;
  if (vinculo.erro && !v) return <ErrorState message={vinculo.erro} onRetry={() => void vinculo.recarregar()} />;
  if (!v) return null;

  return (
    <div>
      <button type="button" className="nexus-back-btn" onClick={() => navigate('/rh/colaboradores')}>
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Voltar para colaboradores
      </button>
      <PageHeader
        title={v.colaborador_nome}
        description={[v.cargo, v.departamento, v.empresa_nome].filter(Boolean).join(' · ') || 'Vínculo na folha'}
        actions={
          <div className="flex flex-wrap gap-2">
            <StatusBadge status={v.status} label={rotulo(v.status)} className="self-center" />
            <NexusButton type="button" variant="outline" onClick={() => navigate(`/rh/colaboradores/${v.id}/editar`)}>
              <Pencil className="h-4 w-4" aria-hidden />
              Editar vínculo
            </NexusButton>
            {v.status !== 'DESLIGADO' ? (
              <NexusButton type="button" variant="outline" className="text-destructive" onClick={() => setDesligando(true)}>
                <Ban className="h-4 w-4" aria-hidden />
                Desligar
              </NexusButton>
            ) : null}
          </div>
        }
      />
      <BannerSucesso mensagem={aviso} />
      <BannerErro mensagem={erroAcao} />

      {desligando ? (
        <DedicatedSection
          title={`Desligar ${v.colaborador_nome}`}
          description="O vínculo sai das próximas folhas a partir da data informada. As verbas rescisórias são calculadas na folha de rescisão."
          onClose={() => setDesligando(false)}
          closeLabel="Voltar sem desligar"
          className="mb-3.5"
        >
          <form onSubmit={desligar} className="grid gap-4 md:grid-cols-2">
            <FormField label="Data do desligamento" required>
              <DateInput
                value={formDesligar.data_demissao}
                onChange={(e) => setFormDesligar((f) => ({ ...f, data_demissao: e.target.value }))}
              />
            </FormField>
            <FormField label="Tipo de rescisão" required>
              <SelectInput
                value={formDesligar.tipo_rescisao}
                onChange={(e) => setFormDesligar((f) => ({ ...f, tipo_rescisao: e.target.value }))}
              >
                {TIPOS_RESCISAO.map((tipo) => (
                  <option key={tipo} value={tipo}>
                    {rotulo(tipo)}
                  </option>
                ))}
              </SelectInput>
            </FormField>
            <FormField label="Aviso prévio (dias)">
              <NumberInput
                min="0"
                step="1"
                value={formDesligar.aviso_previo_dias}
                onChange={(e) => setFormDesligar((f) => ({ ...f, aviso_previo_dias: e.target.value }))}
              />
            </FormField>
            <FormField label="Motivo">
              <TextInput
                value={formDesligar.motivo_demissao}
                onChange={(e) => setFormDesligar((f) => ({ ...f, motivo_demissao: e.target.value }))}
                placeholder="Ex.: reestruturação do setor"
              />
            </FormField>
            <div className="flex flex-col-reverse gap-2 md:col-span-2 sm:flex-row sm:justify-between">
              <NexusButton type="button" variant="outline" onClick={() => setDesligando(false)}>
                Cancelar
              </NexusButton>
              <NexusButton type="submit" variant="destructive" disabled={salvando}>
                {salvando ? 'Desligando…' : 'Confirmar desligamento'}
              </NexusButton>
            </div>
          </form>
        </DedicatedSection>
      ) : null}

      <div className="grid gap-3.5 lg:grid-cols-2">
        <SecaoCard titulo="Dados do vínculo">
          <div className="mb-4 flex items-center gap-3">
            <CadastroAvatar nome={v.colaborador_nome} />
            <div className="min-w-0">
              <p className="truncate whitespace-nowrap text-[15px] font-semibold text-nexus-petrol" title={v.colaborador_nome}>
                {v.colaborador_nome}
              </p>
              <p className="truncate text-xs text-muted-foreground">
                {[v.cpf_mascarado ? `CPF ${v.cpf_mascarado}` : null, v.matricula ? `matrícula ${v.matricula}` : null]
                  .filter(Boolean)
                  .join(' · ') || 'Sem documento/matrícula informados'}
              </p>
            </div>
          </div>
          <dl className="grid grid-cols-2 gap-4">
            <CampoDetalhe rotulo="Empresa" valor={v.empresa_nome || '—'} />
            <CampoDetalhe rotulo="Contrato" valor={rotulo(v.tipo_contrato)} />
            <CampoDetalhe rotulo="Admissão" valor={dataBr(v.data_admissao)} />
            <CampoDetalhe rotulo="Desligamento" valor={v.data_demissao ? dataBr(v.data_demissao) : '—'} />
            <CampoDetalhe rotulo="Salário" valor={moeda(v.salario)} />
            <CampoDetalhe
              rotulo="Jornada"
              valor={v.jornada_horas_semanais ? `${numero(v.jornada_horas_semanais)}h/semana` : '—'}
            />
            <CampoDetalhe rotulo="Dependentes IRRF" valor={String(v.dependentes_irrf ?? 0)} />
            <CampoDetalhe rotulo="Centro de custo" valor={v.centro_custo || '—'} />
            <CampoDetalhe rotulo="Banco" valor={v.banco || '—'} />
            <CampoDetalhe
              rotulo="Agência / conta"
              valor={[v.agencia_mascarada, v.conta_mascarada].filter(Boolean).join(' / ') || '—'}
            />
            <CampoDetalhe rotulo="Chave Pix" valor={v.chave_pix || '—'} />
            <CampoDetalhe rotulo="Observações" valor={v.observacoes || '—'} />
          </dl>
        </SecaoCard>

        <div className="space-y-3.5">
          <SecaoCard
            titulo="Saldo de férias"
            descricao={
              saldoFerias.dados
                ? `Saldo total: ${saldoFerias.dados.saldo_total} dia(s) a gozar.`
                : 'Períodos aquisitivos e vencimento do concessivo.'
            }
            acoes={
              <Link to={`/rh/ferias?vinculo=${v.id}`} className="text-sm font-semibold text-primary hover:underline">
                Programar
              </Link>
            }
          >
            {saldoFerias.dados?.periodos?.length ? (
              <ul className="divide-y divide-border">
                {saldoFerias.dados.periodos.map((periodo, idx) => (
                  <li key={idx} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                    <span className="min-w-0">
                      <span className="block font-medium text-nexus-petrol">
                        {dataBr(periodo.aquisitivo_inicio)} a {dataBr(periodo.aquisitivo_fim)}
                      </span>
                      <span className="block text-xs text-muted-foreground">
                        gozar até {dataBr(periodo.vencimento_concessivo)}
                      </span>
                    </span>
                    <span className="shrink-0 rounded-full bg-primary/10 px-2.5 py-1 text-xs font-bold text-primary">
                      {periodo.saldo_dias} dia(s)
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">
                Nenhum período aquisitivo com saldo (ou saldo ainda não calculado pelo backend).
              </p>
            )}
          </SecaoCard>

          <SecaoCard titulo="Banco de horas do mês" descricao="Horas extras e faltas apuradas no ponto.">
            {bancoHoras.dados ? (
              <dl className="grid grid-cols-3 gap-4">
                <CampoDetalhe rotulo="Extras" valor={`${numero(bancoHoras.dados.horas_extras)}h`} />
                <CampoDetalhe rotulo="Faltas" valor={`${numero(bancoHoras.dados.horas_falta)}h`} />
                <CampoDetalhe rotulo="Saldo" valor={`${numero(bancoHoras.dados.saldo)}h`} />
              </dl>
            ) : (
              <p className="text-sm text-muted-foreground">
                Sem apuração neste mês. Lance ou importe o ponto em{' '}
                <Link to={`/rh/ponto?vinculo=${v.id}`} className="font-semibold text-primary hover:underline">
                  Ponto
                </Link>
                .
              </p>
            )}
          </SecaoCard>

          <SecaoCard
            titulo="Benefícios"
            acoes={
              <Link to={`/rh/beneficios?vinculo=${v.id}`} className="text-sm font-semibold text-primary hover:underline">
                Gerenciar
              </Link>
            }
          >
            {beneficios.dados?.length ? (
              <ul className="divide-y divide-border">
                {beneficios.dados.map((beneficio) => (
                  <li key={beneficio.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                    <span className="min-w-0">
                      <span className="block truncate font-medium text-nexus-petrol">
                        {rotulo(beneficio.tipo)}
                        {beneficio.descricao ? ` · ${beneficio.descricao}` : ''}
                      </span>
                      <span className="block text-xs text-muted-foreground">
                        empresa {moeda(beneficio.valor_empresa)} · colaborador {moeda(beneficio.valor_colaborador)}
                      </span>
                    </span>
                    <StatusBadge status={beneficio.ativo ? 'ATIVO' : 'INATIVO'} label={beneficio.ativo ? 'Ativo' : 'Inativo'} />
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-muted-foreground">Nenhum benefício vinculado a este colaborador.</p>
            )}
          </SecaoCard>

          <SecaoCard titulo="Holerites">
            <EmptyState
              icon={<Receipt className="h-5 w-5" aria-hidden />}
              title="Holerites ficam na folha da competência."
              message="Abra a folha do mês para ver o holerite deste colaborador, os itens e baixar o PDF."
              actionLabel="Ir para folhas"
              onAction={() => navigate(`/rh/folhas?vinculo=${v.id}`)}
            />
          </SecaoCard>
        </div>
      </div>
    </div>
  );
}
