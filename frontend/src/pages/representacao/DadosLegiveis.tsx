/**
 * Mostra dados guardados (objetos vindos da API) como lista legível
 * "rótulo: valor", em vez de JSON cru na tela.
 */

const ROTULOS: Record<string, string> = {
  formula: 'Conta',
  valor_base: 'Valor base',
  valor_base_calculo: 'Valor base do cálculo',
  aliquota: 'Alíquota (%)',
  aliquota_aplicada: 'Alíquota aplicada (%)',
  valor_comissao: 'Valor da comissão',
  valor_liquido_comissao: 'Valor líquido da comissão',
  total_base_calculo: 'Base total',
  total_creditos: 'Créditos',
  total_estornos_fiscais: 'Estornos fiscais',
  total_ajustes_comerciais: 'Ajustes comerciais',
  totais: 'Totais',
  razao_social: 'Razão social',
  cnpj: 'CNPJ',
  modo: 'Modo',
  numero: 'Número',
  serie: 'Série',
  competencia: 'Competência',
  competencia_inicio: 'Competência (início)',
  competencia_fim: 'Competência (fim)',
  data_emissao: 'Data de emissão',
  data_vencimento: 'Vencimento',
  valor_servicos: 'Valor dos serviços',
  valor_deducoes: 'Deduções',
  valor_iss: 'ISS',
  aliquota_iss: 'Alíquota do ISS (%)',
  iss_retido: 'ISS retido',
  total_retencoes: 'Total de retenções',
  valor_liquido_nfse: 'Valor líquido da nota',
  discriminacao: 'Discriminação dos serviços',
  tomador: 'Tomador',
  prestador: 'Prestador',
  representada: 'Representada',
  representada_nome: 'Representada',
  cliente: 'Cliente',
  cliente_nome: 'Cliente',
  observacoes: 'Observações',
  motivo: 'Motivo',
  status: 'Situação',
  regra: 'Regra aplicada',
  faixa: 'Faixa aplicada',
  itens: 'Itens',
  quantidade: 'Quantidade',
  valor: 'Valor',
  valor_total: 'Valor total',
};

function rotulo(chave: string): string {
  if (ROTULOS[chave]) return ROTULOS[chave];
  const texto = chave
    .replace(/_json$/i, '')
    .replace(/snapshot/gi, 'registro')
    .replace(/payload/gi, 'dados')
    .replace(/_/g, ' ')
    .trim();
  return texto ? texto.charAt(0).toUpperCase() + texto.slice(1) : chave;
}

function valorSimples(valor: unknown): string {
  if (valor === null || valor === undefined || valor === '') return '—';
  if (typeof valor === 'boolean') return valor ? 'Sim' : 'Não';
  if (typeof valor === 'number') return valor.toLocaleString('pt-BR');
  return String(valor);
}

function ehObjeto(valor: unknown): valor is Record<string, unknown> {
  return typeof valor === 'object' && valor !== null && !Array.isArray(valor);
}

function Linhas({ dados }: { dados: Record<string, unknown> }) {
  const entradas = Object.entries(dados).filter(
    ([, v]) => v !== null && v !== undefined && v !== '',
  );
  if (entradas.length === 0) {
    return <p className="text-sm text-muted-foreground">Sem dados guardados.</p>;
  }
  return (
    <dl className="space-y-1.5 text-sm">
      {entradas.map(([chave, valor]) => {
        if (ehObjeto(valor)) {
          return (
            <div key={chave} className="pt-1">
              <dt className="font-semibold text-foreground">{rotulo(chave)}</dt>
              <dd className="ml-3 border-l border-border pl-3">
                <Linhas dados={valor} />
              </dd>
            </div>
          );
        }
        if (Array.isArray(valor)) {
          if (valor.length === 0) return null;
          if (valor.every((item) => !ehObjeto(item) && !Array.isArray(item))) {
            return (
              <div key={chave} className="flex flex-wrap gap-x-2">
                <dt className="text-muted-foreground">{rotulo(chave)}:</dt>
                <dd className="font-medium text-foreground">
                  {valor.map(valorSimples).join(', ')}
                </dd>
              </div>
            );
          }
          return (
            <div key={chave} className="pt-1">
              <dt className="font-semibold text-foreground">
                {rotulo(chave)} ({valor.length})
              </dt>
              <dd className="ml-3 space-y-2 border-l border-border pl-3">
                {valor.map((item, i) =>
                  ehObjeto(item) ? (
                    <Linhas key={i} dados={item} />
                  ) : (
                    <p key={i} className="font-medium text-foreground">
                      {valorSimples(item)}
                    </p>
                  ),
                )}
              </dd>
            </div>
          );
        }
        return (
          <div key={chave} className="flex flex-wrap gap-x-2">
            <dt className="text-muted-foreground">{rotulo(chave)}:</dt>
            <dd className="font-medium text-foreground">{valorSimples(valor)}</dd>
          </div>
        );
      })}
    </dl>
  );
}

export function DadosLegiveis({
  dados,
  vazio = 'Sem dados guardados.',
}: {
  dados?: Record<string, unknown> | null;
  vazio?: string;
}) {
  if (!dados || Object.keys(dados).length === 0) {
    return <p className="text-sm text-muted-foreground">{vazio}</p>;
  }
  return (
    <div className="max-h-96 overflow-auto rounded-md bg-muted/30 p-3">
      <Linhas dados={dados} />
    </div>
  );
}
