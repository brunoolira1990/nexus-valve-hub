import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '@/services/api/config';
import { formatMoneyBRL } from '@/lib/numberFields';
import { CadastroKpi } from './CadastroResumo';

type Kpi360 = { rotulo: string; valor: string | number; detalhe?: string; formato?: string };
type Linha360 = {
  titulo: string; detalhe?: string; valor?: string | null;
  data?: string | null; status?: string; rota?: string | null;
};
type Lista360 = { titulo: string; linhas: Linha360[] };
type Secao360 = { titulo: string; itens: { rotulo: string; valor: string }[] };
type Vinculo360 = Record<string, unknown> & {
  id: number; empresa_razao_social?: string; empresa_cnpj?: string;
};
export type Visao360 = {
  tipo: string; id: number; nome: string;
  kpis: Kpi360[]; secoes: Secao360[]; listas: Lista360[];
  vinculos_empresa: Vinculo360[];
  relacoes: { relacao: string; rotulo: string; total: number }[];
};

function fmtKpi(kpi: Kpi360): string {
  if (kpi.formato === 'moeda') return formatMoneyBRL(kpi.valor);
  if (kpi.formato === 'data' && typeof kpi.valor === 'string' && /^\d{4}-\d{2}-\d{2}/.test(kpi.valor)) {
    return new Date(`${kpi.valor.slice(0, 10)}T12:00:00`).toLocaleDateString('pt-BR');
  }
  return String(kpi.valor);
}

function fmtData(data?: string | null): string {
  if (!data) return '';
  return new Date(`${data.slice(0, 10)}T12:00:00`).toLocaleDateString('pt-BR');
}

function detalheVinculo(v: Vinculo360): string {
  const partes: string[] = [];
  if (Number(v.limite_credito) > 0) partes.push(`limite ${formatMoneyBRL(v.limite_credito as string)}`);
  if (v.condicao_pagamento_texto) partes.push(String(v.condicao_pagamento_texto));
  if (Number(v.desconto_percentual) > 0) partes.push(`desconto ${v.desconto_percentual}%`);
  if (v.vendedor_padrao) partes.push(`vendedor ${v.vendedor_padrao}`);
  if (v.prazo_entrega) partes.push(`prazo ${v.prazo_entrega} dia(s)`);
  if (Number(v.valor_km) > 0) partes.push(`${formatMoneyBRL(v.valor_km as string)}/km`);
  if (v.bloqueado) partes.push(`BLOQUEADO${v.motivo_bloqueio ? `: ${v.motivo_bloqueio}` : ''}`);
  return partes.join(' · ') || 'condições padrão do cadastro';
}

/**
 * Detalhe 360 do cadastro (Bruno 2026-12-25): KPIs úteis, histórico
 * recente clicável, condições por empresa e dados resumidos, acima do
 * formulário de edição. Só leitura — editar continua no formulário.
 */
export function Cadastro360Panel({
  path,
  id,
}: {
  /** ex.: 'clientes/' */
  path: string;
  id: number | null;
}) {
  const navigate = useNavigate();
  const [dados, setDados] = useState<Visao360 | null>(null);
  const [erro, setErro] = useState(false);

  useEffect(() => {
    if (!id) return;
    let ativo = true;
    api
      .get<Visao360>(`${path}${id}/visao-360/`)
      .then((r) => { if (ativo) setDados(r.data); })
      .catch(() => { if (ativo) setErro(true); });
    return () => { ativo = false; };
  }, [path, id]);

  if (!id || erro) return null;
  if (!dados) {
    return (
      <section className="nexus-card mb-4 p-5" aria-label="Visão 360">
        <p className="text-sm text-muted-foreground">Carregando visão 360…</p>
      </section>
    );
  }

  return (
    <section className="mb-4 space-y-4" aria-label={`Visão 360 de ${dados.nome}`}>
      <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
        {dados.kpis.map((kpi) => (
          <CadastroKpi
            key={kpi.rotulo}
            rotulo={kpi.rotulo}
            valor={fmtKpi(kpi)}
            detalhe={kpi.detalhe}
          />
        ))}
      </div>

      {dados.vinculos_empresa.length > 0 ? (
        <div className="nexus-card p-5">
          <h2 className="text-base font-semibold text-nexus-petrol">
            Condições por empresa
          </h2>
          <ul className="mt-2 divide-y divide-border">
            {dados.vinculos_empresa.map((v) => (
              <li key={v.id} className="flex flex-wrap items-baseline gap-x-3 py-2 text-sm">
                <span className="font-semibold">{v.empresa_razao_social}</span>
                <span className="text-muted-foreground">{detalheVinculo(v)}</span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {dados.listas.length > 0 ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {dados.listas.map((lista) => (
            <div key={lista.titulo} className="nexus-card p-5">
              <h2 className="text-base font-semibold text-nexus-petrol">{lista.titulo}</h2>
              <ul className="mt-2 divide-y divide-border">
                {lista.linhas.map((linha, i) => {
                  const conteudo = (
                    <>
                      <span className="min-w-0">
                        <span className="block truncate font-medium" title={linha.titulo}>
                          {linha.titulo}
                        </span>
                        {linha.detalhe ? (
                          <span className="block truncate text-xs text-muted-foreground" title={linha.detalhe}>
                            {linha.detalhe}
                          </span>
                        ) : null}
                      </span>
                      <span className="shrink-0 text-right">
                        {linha.valor ? (
                          <span className="block font-semibold tabular-nums">
                            {formatMoneyBRL(linha.valor)}
                          </span>
                        ) : null}
                        <span className="block text-xs tabular-nums text-muted-foreground">
                          {[fmtData(linha.data), linha.status].filter(Boolean).join(' · ')}
                        </span>
                      </span>
                    </>
                  );
                  return (
                    <li key={`${linha.titulo}-${i}`}>
                      {linha.rota ? (
                        <button
                          type="button"
                          className="flex w-full items-center justify-between gap-3 py-2 text-left text-sm hover:bg-muted/40"
                          onClick={() => navigate(linha.rota as string)}
                        >
                          {conteudo}
                        </button>
                      ) : (
                        <div className="flex items-center justify-between gap-3 py-2 text-sm">
                          {conteudo}
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      ) : (
        <div className="nexus-card p-5">
          <p className="text-sm text-muted-foreground">
            Sem movimento ainda: propostas, pedidos, NF-e e títulos deste
            cadastro aparecem aqui quando existirem.
          </p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        {dados.secoes.map((secao) => (
          <div key={secao.titulo} className="nexus-card p-5">
            <h2 className="text-base font-semibold text-nexus-petrol">{secao.titulo}</h2>
            <dl className="mt-2 space-y-1.5 text-sm">
              {secao.itens.map((item) => (
                <div key={item.rotulo} className="flex gap-2">
                  <dt className="w-28 shrink-0 text-muted-foreground">{item.rotulo}</dt>
                  <dd className="min-w-0 break-words font-medium">{item.valor}</dd>
                </div>
              ))}
            </dl>
          </div>
        ))}
      </div>
    </section>
  );
}
