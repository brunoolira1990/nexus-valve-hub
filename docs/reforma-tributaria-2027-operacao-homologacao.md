# Reforma Tributária 2027+ — Guia Operacional e Checklist de Homologação

Este documento consolida a arquitetura implantada nas **Etapas 1 a 5** do redesenho de regras fiscais do **Nexus Valve Hub** para a transição **2026 → 2027–2033+** (IBS, CBS e Imposto Seletivo — NT 2025.002-RTC), bem como o roteiro prático de parametrização, validação, homologação e virada operacional.

> **Princípio inviolável:** nenhuma alíquota, fator de transição, redução ou valor mínimo está fixado no código-fonte. Todos os parâmetros tributários são versionados em banco por vigência (`vigencia_inicio` / `vigencia_fim`) e auditados em `apps.auditoria`.

---

## 1. Mapa Consolidado da Arquitetura (Etapas 1–5)

| Camada | Componentes principais no repositório | Responsabilidade |
|---|---|---|
| **Etapa 1 — Vigências e Catálogos** | `backend/apps/regras_fiscais/models_reforma.py`, `models.py`, `vigencia.py`, `reforma_2027_service.py`, `views_reforma.py`, `auditoria_reforma.py` | Tabelas versionadas sem sobreposição: `CatalogoCstIbsCbs`, `CatalogoClassificacaoTributaria`, `CalendarioTransicaoReforma`, `AliquotaIbsCbsVigencia`, `AliquotaImpostoSeletivoVigencia`, `AliquotaIcmsUF` e `RegraReformaTributaria`. |
| **Etapa 2 — Motor Dual-Tax** | `backend/apps/regras_fiscais/motor_dual_tax.py`, endpoint `POST /api/regras-fiscais/simular/` | Motor determinístico multi-ano que calcula em paralelo o regime atual (ICMS/DIFAL/FCP/IPI/PIS/COFINS) e o regime novo (CBS/IBS UF/IBS Municipal/IS), aplica fatores do calendário vigente e gera trilha de decisão + memória de cálculo auditável. |
| **Etapa 3 — NF-e, Conferência, Apuração e Precificação** | `backend/apps/fiscal/reforma_tributaria/{config,validacoes,xml,danfe,calculo,serializers}.py`, `backend/apps/regras_fiscais/entrada_fiscal.py`, `backend/apps/apuracao_fiscal/{models,services/fechamento}.py`, `backend/apps/comercial/pricing.py` | Emissão XML/DANFE NT 2025.002-RTC (`<IBSCBS>`, `<IBSCBSTot>`, `<IS>`, `<ISTot>`) com ativação granular por empresa/ambiente/vigência; leitura e crédito estimado na conferência de entrada; apuração consolidada em `ApuracaoReforma` (débitos, créditos, diferimento, crédito presumido, estornos, saldos); comparativo opt-in de precificação. |
| **Etapa 4 — Cockpit Fiscal & Simulador** | `frontend/src/pages/RegrasFiscais.tsx`, `frontend/src/services/api/reforma2027.ts`, `frontend/src/components/fiscal/reforma2027/{SimuladorDualTaxPanel,CockpitReforma2027Panel,AuditoriaReformaDrawer}.tsx`, `frontend/src/components/fiscal/NFeReformaTributariaResumo.tsx` | Interface no padrão ERP (TOTVS/SAP/Odoo) para cadastrar vigências, simular múltiplos anos lado a lado, inspecionar trilha de decisão e histórico de auditoria com diff por campo. |
| **Etapa 5 — Hardening & Migração** | `backend/apps/regras_fiscais/reforma_2027_hardening.py`, `views_reforma.py` (lock transacional `pg_advisory_xact_lock`), `management/commands/{verificar_reforma_2027,carregar_reforma_2027,migrar_reforma_legada}.py` | Proteção contra escrita concorrente sobreposta, verificação global de integridade, carga idempotente via JSON externo e migração assistida de regras legadas (`reforma_tributaria` JSONField). |

---

## 2. Roteiro Operacional de Preparação (2026 → 2027+)

### Passo 1 — Carregar catálogos oficiais, calendário e alíquotas por vigência

Cadastre via **Cockpit Reforma 2027+** (`/regras-fiscais` → aba **Cockpit Reforma 2027+**) **ou** importe um arquivo JSON versionado pela equipe fiscal/contábil usando o comando idempotente:

```bash
# 1) Validar tudo em dry-run (sem gravar no banco)
docker compose exec -T backend python manage.py carregar_reforma_2027 \
  --arquivo /caminho/parametros_reforma_2027.json --dry-run

# 2) Aplicar carga idempotente (pode ser reexecutado com segurança)
docker compose exec -T backend python manage.py carregar_reforma_2027 \
  --arquivo /caminho/parametros_reforma_2027.json
```

Estrutura esperada do arquivo JSON (todas as seções são opcionais; os valores numéricos abaixo são **apenas formato ilustrativo** e devem ser preenchidos conforme publicação oficial vigente da RFB/CG-IBS):

```json
{
  "csts": [
    {
      "codigo": "<CST_OFICIAL>",
      "descricao": "Descrição conforme tabela oficial",
      "tributado_integralmente": true,
      "exige_classificacao_tributaria": true,
      "vigencia_inicio": "2027-01-01"
    }
  ],
  "classificacoes": [
    {
      "codigo": "<CCLASS_OFICIAL>",
      "cst_codigo": "<CST_OFICIAL>",
      "descricao": "Classificação conforme tabela oficial",
      "permite_aproveitamento_credito": true,
      "vigencia_inicio": "2027-01-01"
    }
  ],
  "calendarios": [
    {
      "nome": "Fase configurada pela contabilidade",
      "fase": "TRANSICAO_FEDERAL",
      "vigencia_inicio": "2027-01-01",
      "vigencia_fim": "2028-12-31",
      "fator_pis_cofins": "<0_A_100>",
      "fator_icms": "<0_A_100>",
      "fator_cbs": "<0_A_100>",
      "fator_ibs_uf": "<0_A_100>",
      "fator_ibs_municipal": "<0_A_100>",
      "cbs_ativa": true,
      "ibs_ativo": true,
      "is_ativo": false
    }
  ],
  "aliquotas_ibs_cbs": [
    { "tributo": "CBS", "aliquota": "<ALIQUOTA_OFICIAL>", "vigencia_inicio": "2027-01-01" },
    { "tributo": "IBS_UF", "uf": "SP", "aliquota": "<ALIQUOTA_OFICIAL>", "vigencia_inicio": "2027-01-01" },
    { "tributo": "IBS_MUNICIPAL", "uf": "SP", "codigo_municipio_ibge": "3550308", "aliquota": "<ALIQUOTA_OFICIAL>", "vigencia_inicio": "2027-01-01" }
  ]
}
```

### Passo 2 — Migrar regras legadas (`reforma_tributaria` JSONField), se existirem

Caso existam regras antigas de saída ou entrada com o campo JSON `reforma_tributaria` preenchido:

```bash
# 1) Simular migração (dry-run)
docker compose exec -T backend python manage.py migrar_reforma_legada \
  --vigencia-inicio 2027-01-01 --dry-run

# 2) Executar migração idempotente (regras sem CST catalogado ficam listadas como pendentes)
docker compose exec -T backend python manage.py migrar_reforma_legada \
  --vigencia-inicio 2027-01-01
```

### Passo 3 — Verificar consistência global das vigências

```bash
docker compose exec -T backend python manage.py verificar_reforma_2027 --data 2027-01-01
# Para pipelines de homologação (falha também em avisos):
docker compose exec -T backend python manage.py verificar_reforma_2027 --data 2027-01-01 --strict
```

O verificador checa automaticamente:
- Ordens invertidas (`vigencia_fim < vigencia_inicio`) e sobreposições ativas em todas as 7 tabelas versionadas e cenários padrão.
- Coerência entre `cClassTrib` e `CST` pai (vigência contida, redução/diferimento/crédito presumido permitidos).
- Localidade válida em `AliquotaIbsCbsVigencia` (CBS federal sem UF/IBGE; IBS UF com 2 letras; IBS Municipal com UF + 7 dígitos IBGE).
- Lacunas entre faixas consecutivas do `CalendarioTransicaoReforma` e regras legadas JSON ainda não estruturadas.

### Passo 4 — Simular cenários multi-ano antes de ativar XML/DANFE

1. Acesse **Regras Fiscais → Simulador Dual-Tax (2027+)** no frontend (ou `POST /api/regras-fiscais/simular/`).
2. Informe empresa, direção (`SAIDA` ou `ENTRADA`), UF origem/destino, IBGE destino, NCM/produto, CFOP, valor e uma lista de datas (ex.: `2026-06-01`, `2027-06-01`, `2029-06-01`, `2033-06-01`).
3. Confira para cada data:
   - Calendário resolvido e fatores aplicados.
   - Regime atual vs. CBS / IBS UF / IBS Municipal / IS + carga combinada.
   - Memória de cálculo item a item e trilha de decisão (qual regra venceu e qual fonte de alíquota foi utilizada).

---

## 3. Ativação Granular em Homologação e Proteção de 2026

A geração de `<IBSCBS>`, `<IBSCBSTot>`, `<IS>` e `<ISTot>` no XML da NF-e e a seção da Reforma no DANFE seguem **estratégia de proteção padrão** (desligados por padrão para preservar 100% da operação de 2026).

### Precedência de controle (`backend/apps/fiscal/reforma_tributaria/config.py`)

1. **Defaults globais em `settings`** (`REFORMA_TRIBUTARIA_NFE_ENABLED=False`, `REFORMA_TRIBUTARIA_NFE_INCLUIR_XML=False`, `REFORMA_TRIBUTARIA_NFE_INCLUIR_DANFE=False`, `REFORMA_TRIBUTARIA_NFE_PRODUCAO_BLOQUEADA=True`).
2. **Override por vigência no banco** em `CalendarioTransicaoReforma.parametros_extras_json["nfe"]` (chaves: `enabled`, `modo`, `incluir_xml`, `incluir_danfe`, `producao_bloqueada`, `ambientes_permitidos`).
3. **Override explícito por empresa em `settings.REFORMA_TRIBUTARIA_NFE_EMPRESAS[empresa_id]`** (maior precedência operacional; permite piloto em uma única empresa em ambiente `HOMOLOGACAO` mantendo as demais intactas).

### Checklist de Homologação SEFAZ (Ambiente 2 — Homologação)

- [ ] `verificar_reforma_2027 --data <DATA_TESTE>` retorna `ok: true` sem erros.
- [ ] Simulação multi-ano validada pela contabilidade para operações internas, interestaduais, com redução, diferimento, crédito presumido e Imposto Seletivo (quando aplicável).
- [ ] Ativar piloto somente para a empresa de teste em `HOMOLOGACAO` (`producao_bloqueada=True`, `ambientes_permitidos=["HOMOLOGACAO"]`, `incluir_xml=True`, `incluir_danfe=True`).
- [ ] Emitir NF-e em homologação e validar:
  - Presença e consistência aritmética de `<IBSCBS>`, `<IBSCBSTot>`, `<IS>` e `<ISTot>` (quando aplicável).
  - Renderização da seção Reforma no DANFE e no resumo de detalhes da NF-e.
  - Conferência de NF-e de entrada de fornecedor contendo `<IBSCBS>`/`<IS>` com cálculo de crédito estimado.
  - Fechamento de competência em `ApuracaoReforma` (débitos, créditos, diferimentos, créditos presumidos, estornos e saldos por tributo).
- [ ] Somente após autorização formal da SEFAZ + aprovação fiscal/PO, habilitar `PRODUCAO` na janela de vigência oficial (`producao_bloqueada=False`).

### Rollback Imediato

Para retornar instantaneamente ao comportamento puro de 2026 sem alterar código nem banco de notas já emitidas:
- Defina `enabled: false` / `incluir_xml: false` na configuração da empresa (`REFORMA_TRIBUTARIA_NFE_EMPRESAS`) ou no `parametros_extras_json["nfe"]` do calendário vigente.
- Os catálogos, simulações, histórico de auditoria e apurações já gravadas permanecem íntegros para consulta.
