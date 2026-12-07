"""Serviços de hardening, verificação de consistência, carga idempotente e migração legada (Etapa 5).

RESTRIÇÃO INVIOLÁVEL:
- Nenhuma alíquota, percentual, fator de transição, redução ou valor mínimo é fixado em código.
- Todo carregamento consome exclusivamente payloads externos fornecidos pelo operador (JSON).
- A migração de regras legadas (`reforma_tributaria` JSONField) só vincula CST/cClassTrib já
  catalogados em banco, sem inventar registros ou alíquotas.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from django.contrib.auth.models import AbstractBaseUser
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.regras_fiscais.auditoria_reforma import (
    registrar_auditoria_regras_fiscais,
    snapshot_modelo_regras_fiscais,
)
from apps.regras_fiscais.models import (
    AliquotaIbsCbsVigencia,
    AliquotaIcmsUF,
    AliquotaImpostoSeletivoVigencia,
    CalendarioTransicaoReforma,
    CatalogoClassificacaoTributaria,
    CatalogoCstIbsCbs,
    CenarioFiscalEntrada,
    CenarioFiscalSaida,
    RegraFiscalEntrada,
    RegraFiscalSaida,
    RegraReformaTributaria,
)
from apps.regras_fiscais.reforma_2027_service import (
    resolver_calendario_transicao_vigente,
    resolver_classificacao_tributaria_vigente,
    resolver_cst_ibs_cbs_vigente,
)
from apps.regras_fiscais.reforma_tributaria_config import (
    normalizar_percentual_reforma,
    normalizar_reforma_tributaria,
)
from apps.regras_fiscais.vigencia import faixas_vigencia_sobrepoem

ZERO = Decimal('0')
CEM = Decimal('100')


def _parse_date_required(valor: Any, *, campo: str) -> date:
    if isinstance(valor, date):
        return valor
    texto = str(valor or '').strip()
    if not texto:
        raise ValidationError({campo: f'Campo de data obrigatório ausente: {campo}.'})
    try:
        return date.fromisoformat(texto[:10])
    except ValueError as exc:
        raise ValidationError({campo: f'Data inválida em {campo}: {texto} (use YYYY-MM-DD).'}) from exc


def _parse_date_optional(valor: Any, *, campo: str) -> date | None:
    if valor is None or str(valor).strip() == '':
        return None
    return _parse_date_required(valor, campo=campo)


def _parse_decimal_optional(valor: Any, *, campo: str) -> Decimal | None:
    if valor is None or str(valor).strip() == '':
        return None
    if isinstance(valor, Decimal):
        return valor
    try:
        return Decimal(str(valor).strip().replace(',', '.'))
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError({campo: f'Decimal inválido em {campo}: {valor}.'}) from exc


def _parse_bool(valor: Any, *, default: bool = False) -> bool:
    if valor is None:
        return default
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return bool(valor)
    return str(valor).strip().lower() in ('1', 'true', 'sim', 'yes', 's')


def _registrar_ocorrencia(
    lista: list[dict[str, Any]],
    *,
    entidade: str,
    objeto_id: int | None,
    codigo: str,
    mensagem: str,
) -> None:
    lista.append(
        {
            'entidade': entidade,
            'id': objeto_id,
            'codigo': codigo,
            'mensagem': mensagem,
        },
    )


def _checar_sobreposicoes_grupo(
    registros: list[Any],
    *,
    entidade: str,
    rotulo_grupo: str,
    erros: list[dict[str, Any]],
) -> None:
    ordenados = sorted(
        registros,
        key=lambda obj: (
            obj.vigencia_inicio or date.min,
            obj.vigencia_fim or date.max,
            obj.pk or 0,
        ),
    )
    for idx, atual in enumerate(ordenados):
        if atual.vigencia_inicio and atual.vigencia_fim and atual.vigencia_fim < atual.vigencia_inicio:
            _registrar_ocorrencia(
                erros,
                entidade=entidade,
                objeto_id=atual.pk,
                codigo='vigencia_invertida',
                mensagem=(
                    f'{entidade} #{atual.pk} ({rotulo_grupo}): '
                    f'vigencia_fim ({atual.vigencia_fim}) anterior a vigencia_inicio ({atual.vigencia_inicio}).'
                ),
            )
        for prox in ordenados[idx + 1 :]:
            if faixas_vigencia_sobrepoem(
                atual.vigencia_inicio,
                atual.vigencia_fim,
                prox.vigencia_inicio,
                prox.vigencia_fim,
            ):
                _registrar_ocorrencia(
                    erros,
                    entidade=entidade,
                    objeto_id=prox.pk,
                    codigo='vigencia_sobreposta',
                    mensagem=(
                        f'{entidade} #{atual.pk} e #{prox.pk} ({rotulo_grupo}) possuem '
                        f'vigências ativas sobrepostas: '
                        f'({atual.vigencia_inicio}→{atual.vigencia_fim or "aberto"}) vs '
                        f'({prox.vigencia_inicio}→{prox.vigencia_fim or "aberto"}).'
                    ),
                )


def verificar_consistencia_reforma_2027(
    *,
    data_referencia: date | None = None,
) -> dict[str, Any]:
    """
    Executa verificação abrangente de integridade e vigências em todas as tabelas da Reforma 2027+.

    Detecta erros estruturais (inclusive inseridos fora da API via SQL/bulk_create) e emite
    avisos operacionais (lacunas de calendário, regras legadas JSON ainda não estruturadas).
    """
    erros: list[dict[str, Any]] = []
    avisos: list[dict[str, Any]] = []

    # 1) CatalogoCstIbsCbs
    csts = list(CatalogoCstIbsCbs.objects.all())
    csts_ativos_por_cod: dict[str, list[CatalogoCstIbsCbs]] = defaultdict(list)
    for cst in csts:
        if cst.vigencia_fim and cst.vigencia_fim < cst.vigencia_inicio:
            _registrar_ocorrencia(
                erros,
                entidade='CatalogoCstIbsCbs',
                objeto_id=cst.pk,
                codigo='vigencia_invertida',
                mensagem=f'CST {cst.codigo} #{cst.pk} possui vigencia_fim < vigencia_inicio.',
            )
        if cst.ativo:
            csts_ativos_por_cod[cst.codigo].append(cst)
    for cod, grupo in csts_ativos_por_cod.items():
        _checar_sobreposicoes_grupo(
            grupo,
            entidade='CatalogoCstIbsCbs',
            rotulo_grupo=f'CST {cod}',
            erros=erros,
        )

    # 2) CatalogoClassificacaoTributaria
    classifs = list(CatalogoClassificacaoTributaria.objects.select_related('cst').all())
    classifs_ativos_por_cod: dict[str, list[CatalogoClassificacaoTributaria]] = defaultdict(list)
    for cclass in classifs:
        if cclass.ativo:
            classifs_ativos_por_cod[cclass.codigo].append(cclass)
            cst = cclass.cst
            if not cst.ativo:
                _registrar_ocorrencia(
                    erros,
                    entidade='CatalogoClassificacaoTributaria',
                    objeto_id=cclass.pk,
                    codigo='cst_inativo',
                    mensagem=f'cClassTrib {cclass.codigo} #{cclass.pk} ativa vinculada ao CST {cst.codigo} inativo.',
                )
            if cclass.vigencia_inicio < cst.vigencia_inicio:
                _registrar_ocorrencia(
                    erros,
                    entidade='CatalogoClassificacaoTributaria',
                    objeto_id=cclass.pk,
                    codigo='vigencia_fora_do_cst',
                    mensagem=(
                        f'cClassTrib {cclass.codigo} #{cclass.pk} inicia em {cclass.vigencia_inicio}, '
                        f'antes do CST {cst.codigo} ({cst.vigencia_inicio}).'
                    ),
                )
            if cst.vigencia_fim is not None and (
                cclass.vigencia_fim is None or cclass.vigencia_fim > cst.vigencia_fim
            ):
                _registrar_ocorrencia(
                    erros,
                    entidade='CatalogoClassificacaoTributaria',
                    objeto_id=cclass.pk,
                    codigo='vigencia_fora_do_cst',
                    mensagem=(
                        f'cClassTrib {cclass.codigo} #{cclass.pk} excede o fim de vigência '
                        f'do CST {cst.codigo} ({cst.vigencia_fim}).'
                    ),
                )
            if (
                (cclass.percentual_reducao_cbs or ZERO) > ZERO
                or (cclass.percentual_reducao_ibs or ZERO) > ZERO
            ) and not cst.permite_reducao_aliquota:
                _registrar_ocorrencia(
                    erros,
                    entidade='CatalogoClassificacaoTributaria',
                    objeto_id=cclass.pk,
                    codigo='reducao_incompativel_cst',
                    mensagem=f'cClassTrib {cclass.codigo} #{cclass.pk} informa redução, mas CST {cst.codigo} não permite.',
                )
            if cclass.permite_diferimento and not cst.permite_diferimento:
                _registrar_ocorrencia(
                    erros,
                    entidade='CatalogoClassificacaoTributaria',
                    objeto_id=cclass.pk,
                    codigo='diferimento_incompativel_cst',
                    mensagem=f'cClassTrib {cclass.codigo} #{cclass.pk} permite diferimento, mas CST {cst.codigo} não permite.',
                )
            if cclass.permite_credito_presumido and not cst.permite_credito_presumido:
                _registrar_ocorrencia(
                    erros,
                    entidade='CatalogoClassificacaoTributaria',
                    objeto_id=cclass.pk,
                    codigo='credito_presumido_incompativel_cst',
                    mensagem=(
                        f'cClassTrib {cclass.codigo} #{cclass.pk} permite crédito presumido, '
                        f'mas CST {cst.codigo} não permite.'
                    ),
                )
    for cod, grupo in classifs_ativos_por_cod.items():
        _checar_sobreposicoes_grupo(
            grupo,
            entidade='CatalogoClassificacaoTributaria',
            rotulo_grupo=f'cClassTrib {cod}',
            erros=erros,
        )

    # 3) CalendarioTransicaoReforma
    calendarios = list(CalendarioTransicaoReforma.objects.all())
    cals_ativos_por_emp: dict[int | None, list[CalendarioTransicaoReforma]] = defaultdict(list)
    for cal in calendarios:
        if cal.ativo:
            cals_ativos_por_emp[cal.empresa_id].append(cal)
    for emp_id, grupo in cals_ativos_por_emp.items():
        rotulo = f'Empresa #{emp_id}' if emp_id else 'Nacional'
        _checar_sobreposicoes_grupo(
            grupo,
            entidade='CalendarioTransicaoReforma',
            rotulo_grupo=rotulo,
            erros=erros,
        )
        # Verifica lacunas entre faixas consecutivas no mesmo escopo (aviso operacional)
        ordenados = sorted(grupo, key=lambda c: (c.vigencia_inicio, c.pk))
        for prev, nxt in zip(ordenados, ordenados[1:]):
            if prev.vigencia_fim is not None and nxt.vigencia_inicio > prev.vigencia_fim + timedelta(days=1):
                _registrar_ocorrencia(
                    avisos,
                    entidade='CalendarioTransicaoReforma',
                    objeto_id=nxt.pk,
                    codigo='lacuna_calendario',
                    mensagem=(
                        f'Lacuna no calendário [{rotulo}] entre {prev.vigencia_fim} '
                        f'(#{prev.pk}) e {nxt.vigencia_inicio} (#{nxt.pk}).'
                    ),
                )

    if data_referencia is not None:
        if resolver_calendario_transicao_vigente(data_referencia) is None:
            _registrar_ocorrencia(
                avisos,
                entidade='CalendarioTransicaoReforma',
                objeto_id=None,
                codigo='sem_calendario_na_data',
                mensagem=(
                    f'Nenhum calendário nacional de transição ativo cobre a data '
                    f'{data_referencia.isoformat()}.'
                ),
            )

    # 4) AliquotaIbsCbsVigencia
    aliqs_ibscbs = list(AliquotaIbsCbsVigencia.objects.all())
    aliqs_ibscbs_grupo: dict[tuple[str, str, str], list[AliquotaIbsCbsVigencia]] = defaultdict(list)
    for aliq in aliqs_ibscbs:
        if aliq.ativo:
            chave = (aliq.tributo, aliq.uf, aliq.codigo_municipio_ibge)
            aliqs_ibscbs_grupo[chave].append(aliq)
            if aliq.aliquota < ZERO or aliq.aliquota > CEM:
                _registrar_ocorrencia(
                    erros,
                    entidade='AliquotaIbsCbsVigencia',
                    objeto_id=aliq.pk,
                    codigo='aliquota_fora_faixa',
                    mensagem=f'Alíquota #{aliq.pk} ({aliq.tributo}) fora do intervalo [0, 100]: {aliq.aliquota}.',
                )
            if aliq.tributo == AliquotaIbsCbsVigencia.Tributo.CBS and (
                aliq.uf or aliq.codigo_municipio_ibge
            ):
                _registrar_ocorrencia(
                    erros,
                    entidade='AliquotaIbsCbsVigencia',
                    objeto_id=aliq.pk,
                    codigo='localidade_invalida_cbs',
                    mensagem=f'CBS #{aliq.pk} não deve possuir UF ou município IBGE.',
                )
            elif aliq.tributo == AliquotaIbsCbsVigencia.Tributo.IBS_UF and (
                len(aliq.uf or '') != 2 or bool(aliq.codigo_municipio_ibge)
            ):
                _registrar_ocorrencia(
                    erros,
                    entidade='AliquotaIbsCbsVigencia',
                    objeto_id=aliq.pk,
                    codigo='localidade_invalida_ibs_uf',
                    mensagem=f'IBS_UF #{aliq.pk} exige UF (2 letras) sem código IBGE.',
                )
            elif aliq.tributo == AliquotaIbsCbsVigencia.Tributo.IBS_MUNICIPAL and (
                len(aliq.uf or '') != 2 or len(aliq.codigo_municipio_ibge or '') != 7
            ):
                _registrar_ocorrencia(
                    erros,
                    entidade='AliquotaIbsCbsVigencia',
                    objeto_id=aliq.pk,
                    codigo='localidade_invalida_ibs_mun',
                    mensagem=f'IBS_MUNICIPAL #{aliq.pk} exige UF (2 letras) e IBGE (7 dígitos).',
                )
    for (trib, uf, ibge), grupo in aliqs_ibscbs_grupo.items():
        _checar_sobreposicoes_grupo(
            grupo,
            entidade='AliquotaIbsCbsVigencia',
            rotulo_grupo=f'{trib}/{uf or "BR"}/{ibge or "-"}',
            erros=erros,
        )

    # 5) AliquotaImpostoSeletivoVigencia
    aliqs_is = list(AliquotaImpostoSeletivoVigencia.objects.all())
    aliqs_is_grupo: dict[tuple[str, str, int | None], list[AliquotaImpostoSeletivoVigencia]] = defaultdict(list)
    for aliq in aliqs_is:
        if aliq.ativo:
            aliqs_is_grupo[(aliq.tipo_escopo, aliq.ncm, aliq.produto_id)].append(aliq)
    for (escopo, ncm, prod_id), grupo in aliqs_is_grupo.items():
        _checar_sobreposicoes_grupo(
            grupo,
            entidade='AliquotaImpostoSeletivoVigencia',
            rotulo_grupo=f'{escopo}/{ncm or prod_id or "GERAL"}',
            erros=erros,
        )

    # 6) AliquotaIcmsUF (datadas e base)
    aliqs_icms = list(AliquotaIcmsUF.objects.filter(ativo=True))
    icms_datadas_por_uf: dict[str, list[AliquotaIcmsUF]] = defaultdict(list)
    icms_base_por_uf: dict[str, list[AliquotaIcmsUF]] = defaultdict(list)
    for aliq in aliqs_icms:
        if aliq.vigencia_inicio is None:
            icms_base_por_uf[aliq.uf].append(aliq)
        else:
            icms_datadas_por_uf[aliq.uf].append(aliq)
    for uf, grupo in icms_base_por_uf.items():
        if len(grupo) > 1:
            _registrar_ocorrencia(
                erros,
                entidade='AliquotaIcmsUF',
                objeto_id=grupo[1].pk,
                codigo='icms_base_duplicada',
                mensagem=f'UF {uf} possui {len(grupo)} alíquotas base (sem vigência inicial) ativas.',
            )
    for uf, grupo in icms_datadas_por_uf.items():
        _checar_sobreposicoes_grupo(
            grupo,
            entidade='AliquotaIcmsUF',
            rotulo_grupo=f'UF {uf}',
            erros=erros,
        )

    # 7) RegraReformaTributaria
    regras_ref = list(
        RegraReformaTributaria.objects.select_related('cst', 'classificacao_tributaria').all()
    )
    regras_ref_grupo: dict[tuple[Any, ...], list[RegraReformaTributaria]] = defaultdict(list)
    for reg in regras_ref:
        if reg.ativo:
            chave = (
                reg.empresa_id,
                reg.direcao,
                reg.regra_saida_id,
                reg.regra_entrada_id,
                reg.tipo_escopo,
                reg.ncm,
                reg.produto_id,
                reg.uf_origem,
                reg.uf_destino,
                reg.codigo_municipio_destino_ibge,
                reg.regime_tributario,
                reg.tipo_operacao,
            )
            regras_ref_grupo[chave].append(reg)
            if not reg.cst.ativo:
                _registrar_ocorrencia(
                    erros,
                    entidade='RegraReformaTributaria',
                    objeto_id=reg.pk,
                    codigo='cst_inativo',
                    mensagem=f'Regra #{reg.pk} ({reg.nome}) aponta para CST {reg.cst.codigo} inativo.',
                )
            if reg.cst.exige_classificacao_tributaria and not reg.classificacao_tributaria_id:
                _registrar_ocorrencia(
                    erros,
                    entidade='RegraReformaTributaria',
                    objeto_id=reg.pk,
                    codigo='cclasstrib_obrigatoria_ausente',
                    mensagem=(
                        f'Regra #{reg.pk} ({reg.nome}) usa CST {reg.cst.codigo} que exige cClassTrib.'
                    ),
                )
            if reg.classificacao_tributaria_id:
                cclass = reg.classificacao_tributaria
                if not cclass.ativo:
                    _registrar_ocorrencia(
                        erros,
                        entidade='RegraReformaTributaria',
                        objeto_id=reg.pk,
                        codigo='cclasstrib_inativa',
                        mensagem=(
                            f'Regra #{reg.pk} ({reg.nome}) aponta para cClassTrib '
                            f'{cclass.codigo} inativa.'
                        ),
                    )
                if cclass.cst_id != reg.cst_id:
                    _registrar_ocorrencia(
                        erros,
                        entidade='RegraReformaTributaria',
                        objeto_id=reg.pk,
                        codigo='cclasstrib_cst_divergente',
                        mensagem=(
                            f'Regra #{reg.pk} ({reg.nome}) vincula cClassTrib {cclass.codigo} '
                            f'a um CST diferente do cadastrado na classificação.'
                        ),
                    )
            if reg.regra_saida_id and reg.regra_entrada_id:
                _registrar_ocorrencia(
                    erros,
                    entidade='RegraReformaTributaria',
                    objeto_id=reg.pk,
                    codigo='duplo_vinculo_legado',
                    mensagem=f'Regra #{reg.pk} ({reg.nome}) vinculada simultaneamente a saída e entrada.',
                )
    for chave, grupo in regras_ref_grupo.items():
        _checar_sobreposicoes_grupo(
            grupo,
            entidade='RegraReformaTributaria',
            rotulo_grupo=f'{chave[1]}/{chave[4]}/{chave[5] or "-"}',
            erros=erros,
        )

    # 8) Cenários fiscais padrão com vigência datada (verifica sobreposição defensiva)
    for model_cls, nome_ent in (
        (CenarioFiscalSaida, 'CenarioFiscalSaida'),
        (CenarioFiscalEntrada, 'CenarioFiscalEntrada'),
    ):
        padroes = list(model_cls.objects.filter(ativo=True, padrao=True))
        por_escopo: dict[tuple[int | None, str], list[Any]] = defaultdict(list)
        for cen in padroes:
            if cen.vigencia_inicio or cen.vigencia_fim:
                por_escopo[(cen.empresa_id, cen.regime_tributario)].append(cen)
        for (emp_id, reg_trib), grupo in por_escopo.items():
            _checar_sobreposicoes_grupo(
                grupo,
                entidade=nome_ent,
                rotulo_grupo=f'emp={emp_id or "geral"}/regime={reg_trib or "todos"}',
                erros=erros,
            )

    # 9) Diagnóstico de regras legadas com JSON `reforma_tributaria` ainda não estruturadas
    saidas_com_json = 0
    saidas_pendentes = 0
    for rs in RegraFiscalSaida.objects.filter(ativo=True).exclude(reforma_tributaria__isnull=True):
        if not normalizar_reforma_tributaria(rs.reforma_tributaria):
            continue
        saidas_com_json += 1
        if not RegraReformaTributaria.objects.filter(regra_saida_id=rs.pk, ativo=True).exists():
            saidas_pendentes += 1
            _registrar_ocorrencia(
                avisos,
                entidade='RegraFiscalSaida',
                objeto_id=rs.pk,
                codigo='regra_legada_nao_migrada',
                mensagem=(
                    f'RegraFiscalSaida #{rs.pk} possui JSON `reforma_tributaria` sem '
                    f'RegraReformaTributaria vinculada.'
                ),
            )

    entradas_com_json = 0
    entradas_pendentes = 0
    for re_obj in RegraFiscalEntrada.objects.filter(ativo=True).exclude(reforma_tributaria__isnull=True):
        if not normalizar_reforma_tributaria(re_obj.reforma_tributaria):
            continue
        entradas_com_json += 1
        if not RegraReformaTributaria.objects.filter(regra_entrada_id=re_obj.pk, ativo=True).exists():
            entradas_pendentes += 1
            _registrar_ocorrencia(
                avisos,
                entidade='RegraFiscalEntrada',
                objeto_id=re_obj.pk,
                codigo='regra_legada_nao_migrada',
                mensagem=(
                    f'RegraFiscalEntrada #{re_obj.pk} possui JSON `reforma_tributaria` sem '
                    f'RegraReformaTributaria vinculada.'
                ),
            )

    return {
        'ok': len(erros) == 0,
        'data_referencia': data_referencia.isoformat() if data_referencia else None,
        'erros': erros,
        'avisos': avisos,
        'metricas': {
            'csts': len(csts),
            'classificacoes': len(classifs),
            'calendarios': len(calendarios),
            'aliquotas_ibs_cbs': len(aliqs_ibscbs),
            'aliquotas_is': len(aliqs_is),
            'aliquotas_icms_uf_ativas': len(aliqs_icms),
            'regras_reforma': len(regras_ref),
            'legado_saida_com_json': saidas_com_json,
            'legado_saida_pendente_migracao': saidas_pendentes,
            'legado_entrada_com_json': entradas_com_json,
            'legado_entrada_pendente_migracao': entradas_pendentes,
            'total_erros': len(erros),
            'total_avisos': len(avisos),
        },
    }


def _upsert_registro_auditado(
    model_cls,
    *,
    lookup: dict[str, Any],
    defaults: dict[str, Any],
    usuario: AbstractBaseUser | None,
    dry_run: bool,
) -> tuple[Any, str]:
    """Cria ou atualiza registro de forma idempotente, chamando `full_clean()` e registrando auditoria."""
    existente = model_cls.objects.filter(**lookup).first()
    if existente is None:
        inst = model_cls(**lookup, **defaults)
        if hasattr(inst, 'atualizado_por') and usuario is not None:
            inst.atualizado_por = usuario
        inst.full_clean()
        inst.save()
        if not dry_run:
            registrar_auditoria_regras_fiscais(
                usuario=usuario,
                instance=inst,
                operacao='CREATE',
                estado_anterior={},
                acao='carga_reforma_2027',
            )
        return inst, 'criado'

    alterou = False
    for campo, valor in defaults.items():
        if getattr(existente, campo) != valor:
            alterou = True
            break
    if not alterou:
        return existente, 'inalterado'

    antes = snapshot_modelo_regras_fiscais(existente)
    for campo, valor in defaults.items():
        setattr(existente, campo, valor)
    if hasattr(existente, 'atualizado_por') and usuario is not None:
        existente.atualizado_por = usuario
    existente.full_clean()
    existente.save()
    if not dry_run:
        registrar_auditoria_regras_fiscais(
            usuario=usuario,
            instance=existente,
            operacao='UPDATE',
            estado_anterior=antes,
            acao='carga_reforma_2027',
        )
    return existente, 'atualizado'


def carregar_parametros_reforma_json(
    payload: dict[str, Any],
    *,
    dry_run: bool = False,
    usuario: AbstractBaseUser | None = None,
) -> dict[str, Any]:
    """
    Carrega de forma 100% idempotente e validada catálogos, calendários, alíquotas e regras da Reforma 2027+
    a partir de um dicionário/JSON externo fornecido pelo operador.

    NENHUM valor tributário é fixado em código. Se `dry_run=True`, executa toda a validação e
    referências cruzadas dentro de uma transação que é revertida ao final.
    """
    if not isinstance(payload, dict):
        raise ValidationError({'payload': 'O arquivo JSON deve conter um objeto raiz (dict).'})

    por_secao: dict[str, dict[str, int]] = {}
    totais = {'criados': 0, 'atualizados': 0, 'inalterados': 0}

    def _contar(secao: str, status_op: str) -> None:
        bucket = por_secao.setdefault(secao, {'criados': 0, 'atualizados': 0, 'inalterados': 0})
        mapa = {'criado': 'criados', 'atualizado': 'atualizados', 'inalterado': 'inalterados'}
        chave = mapa[status_op]
        bucket[chave] += 1
        totais[chave] += 1

    with transaction.atomic():
        # 1) CSTs
        for item in payload.get('csts') or []:
            vig_ini = _parse_date_required(item.get('vigencia_inicio'), campo='csts.vigencia_inicio')
            vig_fim = _parse_date_optional(item.get('vigencia_fim'), campo='csts.vigencia_fim')
            codigo = str(item.get('codigo') or '').strip()
            _, st = _upsert_registro_auditado(
                CatalogoCstIbsCbs,
                lookup={'codigo': codigo, 'vigencia_inicio': vig_ini},
                defaults={
                    'descricao': str(item.get('descricao') or '').strip(),
                    'tributado_integralmente': _parse_bool(item.get('tributado_integralmente')),
                    'permite_reducao_aliquota': _parse_bool(item.get('permite_reducao_aliquota')),
                    'permite_diferimento': _parse_bool(item.get('permite_diferimento')),
                    'permite_credito_presumido': _parse_bool(item.get('permite_credito_presumido')),
                    'sujeito_monofasia': _parse_bool(item.get('sujeito_monofasia')),
                    'isento_ou_imune': _parse_bool(item.get('isento_ou_imune')),
                    'exige_classificacao_tributaria': _parse_bool(
                        item.get('exige_classificacao_tributaria'),
                        default=True,
                    ),
                    'vigencia_fim': vig_fim,
                    'ativo': _parse_bool(item.get('ativo'), default=True),
                    'fundamento_legal': str(item.get('fundamento_legal') or '').strip(),
                    'observacoes': str(item.get('observacoes') or '').strip(),
                },
                usuario=usuario,
                dry_run=dry_run,
            )
            _contar('csts', st)

        # 2) Classificações tributárias (cClassTrib)
        for item in payload.get('classificacoes') or []:
            vig_ini = _parse_date_required(
                item.get('vigencia_inicio'),
                campo='classificacoes.vigencia_inicio',
            )
            vig_fim = _parse_date_optional(
                item.get('vigencia_fim'),
                campo='classificacoes.vigencia_fim',
            )
            codigo = str(item.get('codigo') or '').strip()
            cst_codigo = str(item.get('cst_codigo') or '').strip()
            cst_obj = resolver_cst_ibs_cbs_vigente(cst_codigo, vig_ini)
            if cst_obj is None:
                raise ValidationError(
                    {
                        'classificacoes': (
                            f'CST "{cst_codigo}" não encontrado/vigente em {vig_ini} para '
                            f'cClassTrib "{codigo}".'
                        ),
                    },
                )
            _, st = _upsert_registro_auditado(
                CatalogoClassificacaoTributaria,
                lookup={'codigo': codigo, 'vigencia_inicio': vig_ini},
                defaults={
                    'cst': cst_obj,
                    'descricao': str(item.get('descricao') or '').strip(),
                    'percentual_reducao_cbs': _parse_decimal_optional(
                        item.get('percentual_reducao_cbs'),
                        campo='classificacoes.percentual_reducao_cbs',
                    ),
                    'percentual_reducao_ibs': _parse_decimal_optional(
                        item.get('percentual_reducao_ibs'),
                        campo='classificacoes.percentual_reducao_ibs',
                    ),
                    'permite_diferimento': _parse_bool(item.get('permite_diferimento')),
                    'permite_credito_presumido': _parse_bool(item.get('permite_credito_presumido')),
                    'permite_aproveitamento_credito': _parse_bool(
                        item.get('permite_aproveitamento_credito'),
                        default=True,
                    ),
                    'exige_imposto_seletivo': _parse_bool(item.get('exige_imposto_seletivo')),
                    'exige_motivo_desoneracao': _parse_bool(item.get('exige_motivo_desoneracao')),
                    'vigencia_fim': vig_fim,
                    'ativo': _parse_bool(item.get('ativo'), default=True),
                    'fundamento_legal': str(item.get('fundamento_legal') or '').strip(),
                    'observacoes': str(item.get('observacoes') or '').strip(),
                },
                usuario=usuario,
                dry_run=dry_run,
            )
            _contar('classificacoes', st)

        # 3) Calendários de transição
        for item in payload.get('calendarios') or []:
            vig_ini = _parse_date_required(
                item.get('vigencia_inicio'),
                campo='calendarios.vigencia_inicio',
            )
            vig_fim = _parse_date_optional(
                item.get('vigencia_fim'),
                campo='calendarios.vigencia_fim',
            )
            emp_id = item.get('empresa_id')
            _, st = _upsert_registro_auditado(
                CalendarioTransicaoReforma,
                lookup={'empresa_id': emp_id, 'vigencia_inicio': vig_ini},
                defaults={
                    'nome': str(item.get('nome') or '').strip(),
                    'fase': str(
                        item.get('fase') or CalendarioTransicaoReforma.Fase.PERSONALIZADA,
                    ).strip(),
                    'vigencia_fim': vig_fim,
                    'fator_pis_cofins': _parse_decimal_optional(
                        item.get('fator_pis_cofins'),
                        campo='calendarios.fator_pis_cofins',
                    ),
                    'fator_icms': _parse_decimal_optional(
                        item.get('fator_icms'),
                        campo='calendarios.fator_icms',
                    ),
                    'fator_iss': _parse_decimal_optional(
                        item.get('fator_iss'),
                        campo='calendarios.fator_iss',
                    ),
                    'fator_ipi': _parse_decimal_optional(
                        item.get('fator_ipi'),
                        campo='calendarios.fator_ipi',
                    ),
                    'fator_cbs': _parse_decimal_optional(
                        item.get('fator_cbs'),
                        campo='calendarios.fator_cbs',
                    ),
                    'fator_ibs_uf': _parse_decimal_optional(
                        item.get('fator_ibs_uf'),
                        campo='calendarios.fator_ibs_uf',
                    ),
                    'fator_ibs_municipal': _parse_decimal_optional(
                        item.get('fator_ibs_municipal'),
                        campo='calendarios.fator_ibs_municipal',
                    ),
                    'cbs_ativa': _parse_bool(item.get('cbs_ativa')),
                    'ibs_ativo': _parse_bool(item.get('ibs_ativo')),
                    'is_ativo': _parse_bool(item.get('is_ativo')),
                    'compensavel_com_tributos_atuais': _parse_bool(
                        item.get('compensavel_com_tributos_atuais'),
                    ),
                    'parametros_extras_json': (
                        dict(item['parametros_extras_json'])
                        if isinstance(item.get('parametros_extras_json'), dict)
                        else {}
                    ),
                    'ativo': _parse_bool(item.get('ativo'), default=True),
                    'fundamento_legal': str(item.get('fundamento_legal') or '').strip(),
                    'observacoes': str(item.get('observacoes') or '').strip(),
                },
                usuario=usuario,
                dry_run=dry_run,
            )
            _contar('calendarios', st)

        # 4) Alíquotas IBS/CBS
        for item in payload.get('aliquotas_ibs_cbs') or []:
            vig_ini = _parse_date_required(
                item.get('vigencia_inicio'),
                campo='aliquotas_ibs_cbs.vigencia_inicio',
            )
            vig_fim = _parse_date_optional(
                item.get('vigencia_fim'),
                campo='aliquotas_ibs_cbs.vigencia_fim',
            )
            tributo = str(item.get('tributo') or '').strip().upper()
            uf = str(item.get('uf') or '').strip().upper()
            ibge = ''.join(ch for ch in str(item.get('codigo_municipio_ibge') or '') if ch.isdigit())
            aliq_dec = _parse_decimal_optional(
                item.get('aliquota'),
                campo='aliquotas_ibs_cbs.aliquota',
            )
            if aliq_dec is None:
                raise ValidationError({'aliquotas_ibs_cbs': 'Campo aliquota é obrigatório.'})
            _, st = _upsert_registro_auditado(
                AliquotaIbsCbsVigencia,
                lookup={
                    'tributo': tributo,
                    'uf': uf,
                    'codigo_municipio_ibge': ibge,
                    'vigencia_inicio': vig_ini,
                },
                defaults={
                    'nome_localidade': str(item.get('nome_localidade') or '').strip(),
                    'aliquota': aliq_dec,
                    'vigencia_fim': vig_fim,
                    'ativo': _parse_bool(item.get('ativo'), default=True),
                    'fundamento_legal': str(item.get('fundamento_legal') or '').strip(),
                    'observacoes': str(item.get('observacoes') or '').strip(),
                },
                usuario=usuario,
                dry_run=dry_run,
            )
            _contar('aliquotas_ibs_cbs', st)

        # 5) Alíquotas Imposto Seletivo (IS)
        for item in payload.get('aliquotas_is') or []:
            vig_ini = _parse_date_required(
                item.get('vigencia_inicio'),
                campo='aliquotas_is.vigencia_inicio',
            )
            vig_fim = _parse_date_optional(
                item.get('vigencia_fim'),
                campo='aliquotas_is.vigencia_fim',
            )
            tipo_escopo = str(
                item.get('tipo_escopo') or AliquotaImpostoSeletivoVigencia.TipoEscopo.NCM,
            ).strip().upper()
            ncm = ''.join(ch for ch in str(item.get('ncm') or '') if ch.isdigit())
            produto_id = item.get('produto_id')
            _, st = _upsert_registro_auditado(
                AliquotaImpostoSeletivoVigencia,
                lookup={
                    'tipo_escopo': tipo_escopo,
                    'ncm': ncm,
                    'produto_id': produto_id,
                    'vigencia_inicio': vig_ini,
                },
                defaults={
                    'descricao': str(item.get('descricao') or '').strip(),
                    'modalidade_calculo': str(
                        item.get('modalidade_calculo')
                        or AliquotaImpostoSeletivoVigencia.ModalidadeCalculo.AD_VALOREM,
                    ).strip().upper(),
                    'aliquota_ad_valorem': _parse_decimal_optional(
                        item.get('aliquota_ad_valorem'),
                        campo='aliquotas_is.aliquota_ad_valorem',
                    ),
                    'valor_especifico_unidade': _parse_decimal_optional(
                        item.get('valor_especifico_unidade'),
                        campo='aliquotas_is.valor_especifico_unidade',
                    ),
                    'unidade_tributavel': str(item.get('unidade_tributavel') or '').strip(),
                    'vigencia_fim': vig_fim,
                    'ativo': _parse_bool(item.get('ativo'), default=True),
                    'fundamento_legal': str(item.get('fundamento_legal') or '').strip(),
                    'observacoes': str(item.get('observacoes') or '').strip(),
                },
                usuario=usuario,
                dry_run=dry_run,
            )
            _contar('aliquotas_is', st)

        # 6) Alíquotas ICMS por UF (versionadas)
        for item in payload.get('aliquotas_icms_uf') or []:
            uf = str(item.get('uf') or '').strip().upper()
            vig_ini = _parse_date_optional(
                item.get('vigencia_inicio'),
                campo='aliquotas_icms_uf.vigencia_inicio',
            )
            vig_fim = _parse_date_optional(
                item.get('vigencia_fim'),
                campo='aliquotas_icms_uf.vigencia_fim',
            )
            aliq_interna = _parse_decimal_optional(
                item.get('aliquota_interna'),
                campo='aliquotas_icms_uf.aliquota_interna',
            )
            aliq_inter = _parse_decimal_optional(
                item.get('aliquota_interestadual'),
                campo='aliquotas_icms_uf.aliquota_interestadual',
            )
            if aliq_interna is None or aliq_inter is None:
                raise ValidationError(
                    {
                        'aliquotas_icms_uf': (
                            'Informe aliquota_interna e aliquota_interestadual para cada UF.'
                        ),
                    },
                )
            _, st = _upsert_registro_auditado(
                AliquotaIcmsUF,
                lookup={'uf': uf, 'vigencia_inicio': vig_ini},
                defaults={
                    'alias': str(item.get('alias') or '').strip()[:32],
                    'aliquota_interna': aliq_interna,
                    'aliquota_interestadual': aliq_inter,
                    'aliquota_fcp': _parse_decimal_optional(
                        item.get('aliquota_fcp'),
                        campo='aliquotas_icms_uf.aliquota_fcp',
                    ),
                    'usa_base_dupla': _parse_bool(item.get('usa_base_dupla'), default=False),
                    'vigencia_fim': vig_fim,
                    'ativo': _parse_bool(item.get('ativo'), default=True),
                },
                usuario=usuario,
                dry_run=dry_run,
            )
            _contar('aliquotas_icms_uf', st)

        # 7) Regras da Reforma Tributária estruturadas
        for item in payload.get('regras_reforma') or []:
            vig_ini = _parse_date_required(
                item.get('vigencia_inicio'),
                campo='regras_reforma.vigencia_inicio',
            )
            vig_fim = _parse_date_optional(
                item.get('vigencia_fim'),
                campo='regras_reforma.vigencia_fim',
            )
            cst_codigo = str(item.get('cst_codigo') or '').strip()
            cst_obj = resolver_cst_ibs_cbs_vigente(cst_codigo, vig_ini)
            if cst_obj is None:
                raise ValidationError(
                    {
                        'regras_reforma': (
                            f'CST "{cst_codigo}" não encontrado/vigente em {vig_ini} para '
                            f'regra "{item.get("nome")}".'
                        ),
                    },
                )
            cclass_obj = None
            cclass_cod = str(item.get('classificacao_tributaria_codigo') or '').strip()
            if cclass_cod:
                cclass_obj = resolver_classificacao_tributaria_vigente(cclass_cod, vig_ini)
                if cclass_obj is None:
                    raise ValidationError(
                        {
                            'regras_reforma': (
                                f'cClassTrib "{cclass_cod}" não encontrada/vigente em {vig_ini}.'
                            ),
                        },
                    )
            direcao = str(item.get('direcao') or RegraReformaTributaria.Direcao.SAIDA).strip().upper()
            tipo_escopo = str(
                item.get('tipo_escopo') or RegraReformaTributaria.TipoEscopo.GERAL,
            ).strip().upper()
            ncm = ''.join(ch for ch in str(item.get('ncm') or '') if ch.isdigit())
            uf_origem = str(item.get('uf_origem') or '').strip().upper()
            uf_destino = str(item.get('uf_destino') or '').strip().upper()
            ibge_dest = ''.join(
                ch for ch in str(item.get('codigo_municipio_destino_ibge') or '') if ch.isdigit()
            )
            _, st = _upsert_registro_auditado(
                RegraReformaTributaria,
                lookup={
                    'empresa_id': item.get('empresa_id'),
                    'direcao': direcao,
                    'regra_saida_id': item.get('regra_saida_id'),
                    'regra_entrada_id': item.get('regra_entrada_id'),
                    'tipo_escopo': tipo_escopo,
                    'ncm': ncm,
                    'produto_id': item.get('produto_id'),
                    'uf_origem': uf_origem,
                    'uf_destino': uf_destino,
                    'codigo_municipio_destino_ibge': ibge_dest,
                    'regime_tributario': str(item.get('regime_tributario') or '').strip(),
                    'tipo_operacao': str(item.get('tipo_operacao') or '').strip(),
                    'vigencia_inicio': vig_ini,
                },
                defaults={
                    'nome': str(item.get('nome') or '').strip(),
                    'codigo': str(item.get('codigo') or '').strip(),
                    'cst': cst_obj,
                    'classificacao_tributaria': cclass_obj,
                    'aliquota_cbs_override': _parse_decimal_optional(
                        item.get('aliquota_cbs_override'),
                        campo='regras_reforma.aliquota_cbs_override',
                    ),
                    'aliquota_ibs_uf_override': _parse_decimal_optional(
                        item.get('aliquota_ibs_uf_override'),
                        campo='regras_reforma.aliquota_ibs_uf_override',
                    ),
                    'aliquota_ibs_municipal_override': _parse_decimal_optional(
                        item.get('aliquota_ibs_municipal_override'),
                        campo='regras_reforma.aliquota_ibs_municipal_override',
                    ),
                    'reducao_cbs_override': _parse_decimal_optional(
                        item.get('reducao_cbs_override'),
                        campo='regras_reforma.reducao_cbs_override',
                    ),
                    'reducao_ibs_override': _parse_decimal_optional(
                        item.get('reducao_ibs_override'),
                        campo='regras_reforma.reducao_ibs_override',
                    ),
                    'diferimento_cbs': _parse_decimal_optional(
                        item.get('diferimento_cbs'),
                        campo='regras_reforma.diferimento_cbs',
                    ),
                    'diferimento_ibs': _parse_decimal_optional(
                        item.get('diferimento_ibs'),
                        campo='regras_reforma.diferimento_ibs',
                    ),
                    'credito_presumido_cbs': _parse_decimal_optional(
                        item.get('credito_presumido_cbs'),
                        campo='regras_reforma.credito_presumido_cbs',
                    ),
                    'credito_presumido_ibs': _parse_decimal_optional(
                        item.get('credito_presumido_ibs'),
                        campo='regras_reforma.credito_presumido_ibs',
                    ),
                    'modo_base_ibs_cbs': str(item.get('modo_base_ibs_cbs') or '').strip(),
                    'deduzir_icms_base': _parse_bool(item.get('deduzir_icms_base')),
                    'deduzir_pis_base': _parse_bool(item.get('deduzir_pis_base')),
                    'deduzir_cofins_base': _parse_bool(item.get('deduzir_cofins_base')),
                    'deduzir_ipi_base': _parse_bool(item.get('deduzir_ipi_base')),
                    'deduzir_iss_base': _parse_bool(item.get('deduzir_iss_base')),
                    'fonte_regra_base': str(item.get('fonte_regra_base') or 'pendente').strip(),
                    'prioridade': int(item.get('prioridade') or 0),
                    'vigencia_fim': vig_fim,
                    'ativo': _parse_bool(item.get('ativo'), default=True),
                    'fundamento_legal': str(item.get('fundamento_legal') or '').strip(),
                    'observacoes': str(item.get('observacoes') or '').strip(),
                },
                usuario=usuario,
                dry_run=dry_run,
            )
            _contar('regras_reforma', st)

        if dry_run:
            transaction.set_rollback(True)

    return {
        'dry_run': dry_run,
        'totais': totais,
        'por_secao': por_secao,
    }


def _decimal_override_legado(norm: dict[str, Any], chave: str) -> Decimal | None:
    if chave not in norm or norm[chave] in (None, ''):
        return None
    return normalizar_percentual_reforma(norm[chave])


def _extrair_escopo_regra_legada(regra: Any) -> tuple[str, str, int | None]:
    escopo = getattr(regra, 'escopo', None)
    if escopo is not None:
        return (
            escopo.tipo_escopo or RegraReformaTributaria.TipoEscopo.GERAL,
            ''.join(ch for ch in str(escopo.ncm or '') if ch.isdigit()),
            escopo.produto_id,
        )
    return RegraReformaTributaria.TipoEscopo.GERAL, '', None


def migrar_regras_legadas_reforma(
    *,
    vigencia_inicio: date,
    vigencia_fim: date | None = None,
    dry_run: bool = False,
    usuario: AbstractBaseUser | None = None,
) -> dict[str, Any]:
    """
    Converte de forma idempotente configurações legadas de `reforma_tributaria` (JSONField) em
    `RegraFiscalSaida` e `RegraFiscalEntrada` para registros estruturados `RegraReformaTributaria`.

    Não cria nem inventa CST/cClassTrib: se o código não estiver catalogado no banco na data
    `vigencia_inicio`, reporta em `pendentes` e segue sem corromper dados.
    """
    migradas: list[dict[str, Any]] = []
    ja_migradas: list[dict[str, Any]] = []
    pendentes: list[dict[str, Any]] = []

    def _processar_regra(regra: Any, *, direcao: str) -> None:
        norm = normalizar_reforma_tributaria(getattr(regra, 'reforma_tributaria', None))
        if not norm:
            return

        origem = 'RegraFiscalSaida' if direcao == RegraReformaTributaria.Direcao.SAIDA else 'RegraFiscalEntrada'
        filtro_existente = (
            {'regra_saida_id': regra.pk}
            if direcao == RegraReformaTributaria.Direcao.SAIDA
            else {'regra_entrada_id': regra.pk}
        )
        existente = RegraReformaTributaria.objects.filter(
            **filtro_existente,
            vigencia_inicio=vigencia_inicio,
        ).first()
        if existente is not None:
            ja_migradas.append(
                {
                    'origem': origem,
                    'regra_legada_id': regra.pk,
                    'regra_reforma_id': existente.pk,
                },
            )
            return

        cst_cod = str(norm.get('cst_ibs_cbs') or '').strip()
        if not cst_cod:
            pendentes.append(
                {
                    'origem': origem,
                    'regra_legada_id': regra.pk,
                    'motivo': 'JSON reforma_tributaria não informa cst_ibs_cbs.',
                },
            )
            return

        cst_obj = resolver_cst_ibs_cbs_vigente(cst_cod, vigencia_inicio)
        if cst_obj is None:
            pendentes.append(
                {
                    'origem': origem,
                    'regra_legada_id': regra.pk,
                    'motivo': f'CST "{cst_cod}" não está catalogado/vigente em {vigencia_inicio.isoformat()}.',
                },
            )
            return

        cclass_cod = str(norm.get('classificacao_tributaria') or '').strip()
        cclass_obj = None
        if cclass_cod:
            cclass_obj = resolver_classificacao_tributaria_vigente(cclass_cod, vigencia_inicio)
            if cclass_obj is None:
                pendentes.append(
                    {
                        'origem': origem,
                        'regra_legada_id': regra.pk,
                        'motivo': (
                            f'cClassTrib "{cclass_cod}" não está catalogada/vigente em '
                            f'{vigencia_inicio.isoformat()}.'
                        ),
                    },
                )
                return
            if cclass_obj.cst_id != cst_obj.pk:
                pendentes.append(
                    {
                        'origem': origem,
                        'regra_legada_id': regra.pk,
                        'motivo': (
                            f'cClassTrib "{cclass_cod}" pertence ao CST {cclass_obj.cst.codigo}, '
                            f'divergindo do CST "{cst_cod}".'
                        ),
                    },
                )
                return
        elif cst_obj.exige_classificacao_tributaria:
            pendentes.append(
                {
                    'origem': origem,
                    'regra_legada_id': regra.pk,
                    'motivo': (
                        f'CST "{cst_cod}" exige classificacao_tributaria (cClassTrib), '
                        f'ausente no JSON legado.'
                    ),
                },
            )
            return

        tipo_escopo, ncm, produto_id = _extrair_escopo_regra_legada(regra)
        cenario = getattr(regra, 'cenario', None)
        empresa_id = getattr(cenario, 'empresa_id', None) if cenario is not None else None
        regime_trib = getattr(cenario, 'regime_tributario', '') if cenario is not None else ''
        uf_origem = (getattr(regra, 'uf_origem', '') or '').strip().upper()
        uf_destino = (getattr(regra, 'uf_destino', '') or '').strip().upper()
        tipo_op = (
            getattr(regra, 'tipo_operacao', '')
            or getattr(regra, 'tipo_operacao_fiscal', '')
            or ''
        ).strip()
        nome_base = (
            getattr(regra, 'nome', '')
            or getattr(regra, 'descricao_cenario', '')
            or f'{origem} #{regra.pk}'
        ).strip()

        inst = RegraReformaTributaria(
            nome=f'[Migrada] {nome_base}'[:160],
            codigo=(getattr(regra, 'codigo', '') or f'LEG-{direcao[:3]}-{regra.pk}')[:40],
            empresa_id=empresa_id,
            direcao=direcao,
            regra_saida_id=regra.pk if direcao == RegraReformaTributaria.Direcao.SAIDA else None,
            regra_entrada_id=regra.pk if direcao == RegraReformaTributaria.Direcao.ENTRADA else None,
            tipo_escopo=tipo_escopo,
            ncm=ncm,
            produto_id=produto_id,
            uf_origem=uf_origem,
            uf_destino=uf_destino,
            regime_tributario=regime_trib,
            tipo_operacao=tipo_op,
            cst=cst_obj,
            classificacao_tributaria=cclass_obj,
            aliquota_cbs_override=_decimal_override_legado(norm, 'aliquota_cbs'),
            aliquota_ibs_uf_override=_decimal_override_legado(norm, 'aliquota_ibs_estadual'),
            aliquota_ibs_municipal_override=_decimal_override_legado(norm, 'aliquota_ibs_municipal'),
            reducao_cbs_override=_decimal_override_legado(norm, 'reducao_cbs'),
            reducao_ibs_override=_decimal_override_legado(norm, 'reducao_ibs'),
            diferimento_cbs=_decimal_override_legado(norm, 'diferimento_cbs'),
            diferimento_ibs=_decimal_override_legado(norm, 'diferimento_ibs'),
            credito_presumido_cbs=_decimal_override_legado(norm, 'credito_presumido_cbs'),
            credito_presumido_ibs=_decimal_override_legado(norm, 'credito_presumido_ibs'),
            modo_base_ibs_cbs=str(norm.get('modo_base_ibs_cbs') or '').strip()[:40],
            deduzir_icms_base=_parse_bool(norm.get('deduzir_icms_base_ibs_cbs')),
            deduzir_pis_base=_parse_bool(norm.get('deduzir_pis_base_ibs_cbs')),
            deduzir_cofins_base=_parse_bool(norm.get('deduzir_cofins_base_ibs_cbs')),
            deduzir_ipi_base=_parse_bool(norm.get('deduzir_ipi_base_ibs_cbs')),
            deduzir_iss_base=_parse_bool(norm.get('deduzir_iss_base_ibs_cbs')),
            fonte_regra_base=str(norm.get('fonte_regra_base_ibs_cbs') or 'pendente').strip()[:32],
            prioridade=int(getattr(regra, 'prioridade', 0) or 0),
            vigencia_inicio=vigencia_inicio,
            vigencia_fim=vigencia_fim,
            ativo=bool(getattr(regra, 'ativo', True)),
            observacoes=str(norm.get('observacoes') or '').strip(),
            atualizado_por=usuario,
        )
        try:
            inst.full_clean()
        except ValidationError as exc:
            pendentes.append(
                {
                    'origem': origem,
                    'regra_legada_id': regra.pk,
                    'motivo': f'Falha de validação ao migrar: {exc.message_dict if hasattr(exc, "message_dict") else exc.messages}',
                },
            )
            return

        inst.save()
        if not dry_run:
            registrar_auditoria_regras_fiscais(
                usuario=usuario,
                instance=inst,
                operacao='CREATE',
                estado_anterior={},
                acao='migracao_reforma_legada',
            )
        migradas.append(
            {
                'origem': origem,
                'regra_legada_id': regra.pk,
                'regra_reforma_id': inst.pk,
                'cst': cst_obj.codigo,
                'cclasstrib': cclass_obj.codigo if cclass_obj else '',
            },
        )

    with transaction.atomic():
        for rs in RegraFiscalSaida.objects.select_related('cenario', 'escopo').exclude(
            reforma_tributaria__isnull=True,
        ):
            _processar_regra(rs, direcao=RegraReformaTributaria.Direcao.SAIDA)

        for re_obj in RegraFiscalEntrada.objects.select_related('cenario', 'escopo').exclude(
            reforma_tributaria__isnull=True,
        ):
            _processar_regra(re_obj, direcao=RegraReformaTributaria.Direcao.ENTRADA)

        if dry_run:
            transaction.set_rollback(True)

    return {
        'dry_run': dry_run,
        'vigencia_inicio': vigencia_inicio.isoformat(),
        'vigencia_fim': vigencia_fim.isoformat() if vigencia_fim else None,
        'totais': {
            'migradas': len(migradas),
            'ja_migradas': len(ja_migradas),
            'pendentes': len(pendentes),
        },
        'migradas': migradas,
        'ja_migradas': ja_migradas,
        'pendentes': pendentes,
    }
