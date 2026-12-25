"""Visão 360 do cadastro (Bruno 2026-12-25: cadastro estava muito básico).

Payload único para cliente/fornecedor/transportadora/empresa:
KPIs úteis, dados/contatos/endereços, condições por empresa e
histórico recente (propostas, pedidos, NF-e, títulos) com rota para
abrir o documento. Só leitura; escopo de empresa do usuário respeitado
nos documentos (restrito só soma as empresas que acessa).
"""

from __future__ import annotations

from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.core.empresa_escopo import empresas_acessiveis
from apps.core.rbac import usuario_restrito

from .models import Cliente, Empresa, Fornecedor, Transportadora
from .utils import normalizar_cnpj

ZERO = Decimal('0')


def _moeda(valor) -> str:
    return str(Decimal(valor or 0).quantize(Decimal('0.01')))


def _data(valor):
    return valor.isoformat() if valor else None


def _mascarar_cnpj(cnpj: str) -> str:
    limpo = normalizar_cnpj(cnpj or '')
    if len(limpo) != 14:
        return cnpj or '—'
    return f'{limpo[:2]}.***.***/{limpo[8:12]}-{limpo[12:]}'


def _mascarar_conta(conta: str) -> str:
    limpo = (conta or '').strip()
    if len(limpo) <= 2:
        return limpo
    return f'•••{limpo[-2:]}'


def _endereco(obj) -> str:
    partes = [
        ' '.join(x for x in [obj.logradouro, obj.numero] if x),
        obj.complemento,
        obj.bairro,
        '/'.join(x for x in [obj.cidade, obj.uf] if x),
        obj.cep,
    ]
    return ' · '.join(p for p in partes if p) or '—'


def _kpi(rotulo, valor, detalhe='', formato='numero', rota=None):
    # Bruno 25/12: tudo ligado — KPI clicável abre o destino já filtrado.
    return {
        'rotulo': rotulo, 'valor': valor,
        'detalhe': detalhe, 'formato': formato, 'rota': rota,
    }


def _linha(titulo, detalhe='', valor=None, data=None, status='', rota=None):
    return {
        'titulo': titulo, 'detalhe': detalhe,
        'valor': _moeda(valor) if valor is not None else None,
        'data': _data(data), 'status': status or '', 'rota': rota,
    }


def _ids_empresas(request):
    """None = todas (admin/legado); lista = só as acessíveis (restrito)."""
    if usuario_restrito(request.user):
        return [e.pk for e in empresas_acessiveis(request.user)]
    return None


def _filtrar_empresa(qs, campo, ids):
    if ids is None:
        return qs
    return qs.filter(**{f'{campo}_id__in': ids})


def _titulos_resumo(qs):
    hoje = timezone.localdate()
    abertos = qs.exclude(status__in=('PAGO', 'RECEBIDO', 'CANCELADO')).filter(
        cancelado=False,
    )
    vencidos = abertos.filter(data_vencimento__lt=hoje)
    return {
        'aberto': abertos.aggregate(v=Sum('valor_aberto'))['v'] or ZERO,
        'aberto_qtd': abertos.count(),
        'vencido': vencidos.aggregate(v=Sum('valor_aberto'))['v'] or ZERO,
        'vencido_qtd': vencidos.count(),
        'proximo_vencimento': (
            abertos.order_by('data_vencimento')
            .values_list('data_vencimento', flat=True).first()
        ),
    }


def _vinculos(obj, serializer_cls):
    if not hasattr(obj, 'vinculos_empresa'):
        return []
    return serializer_cls(
        obj.vinculos_empresa.select_related('empresa').all(), many=True,
    ).data


def _relacoes(obj):
    itens = []
    for rel in obj._meta.related_objects:
        acessor = rel.get_accessor_name()
        if not acessor:
            continue
        try:
            total = getattr(obj, acessor).count()
        except Exception:
            continue
        if total:
            itens.append({
                'relacao': acessor,
                'rotulo': str(rel.related_model._meta.verbose_name_plural),
                'total': total,
            })
    itens.sort(key=lambda i: -i['total'])
    return itens


def _secoes_comuns(obj, *, fiscal_extra=None):
    secoes = [
        {'titulo': 'Dados', 'itens': [
            {'rotulo': 'Razão social', 'valor': obj.razao_social},
            {'rotulo': 'Nome fantasia', 'valor': obj.nome_fantasia or '—'},
            {'rotulo': 'CNPJ', 'valor': _mascarar_cnpj(obj.cnpj)},
            {'rotulo': 'IE', 'valor': getattr(obj, 'ie', '') or '—'},
            {'rotulo': 'IM', 'valor': getattr(obj, 'inscricao_municipal', '') or getattr(obj, 'im', '') or '—'},
            {'rotulo': 'Regime', 'valor': getattr(obj, 'regime_tributario', '') or '—'},
            {'rotulo': 'CNAE', 'valor': getattr(obj, 'cnae', '') or '—'},
            {'rotulo': 'SUFRAMA', 'valor': getattr(obj, 'suframa', '') or '—'},
        ]},
        {'titulo': 'Contato e endereço', 'itens': [
            {'rotulo': 'Contato', 'valor': getattr(obj, 'contato_responsavel', '') or getattr(obj, 'contato', '') or '—'},
            {'rotulo': 'Telefone', 'valor': obj.telefone or '—'},
            {'rotulo': 'Celular', 'valor': getattr(obj, 'celular', '') or '—'},
            {'rotulo': 'E-mail', 'valor': obj.email or '—'},
            {'rotulo': 'E-mail NF-e', 'valor': getattr(obj, 'email_nf', '') or '—'},
            {'rotulo': 'Endereço', 'valor': _endereco(obj)},
        ]},
    ]
    if getattr(obj, 'banco', ''):
        secoes.append({'titulo': 'Bancário', 'itens': [
            {'rotulo': 'Banco', 'valor': obj.banco},
            {'rotulo': 'Agência', 'valor': obj.agencia or '—'},
            {'rotulo': 'Conta', 'valor': _mascarar_conta(obj.conta)},
            {'rotulo': 'Tipo', 'valor': getattr(obj, 'tipo_conta', '') or '—'},
        ]})
    if fiscal_extra:
        secoes.extend(fiscal_extra)
    return secoes


def _cliente_360(request, cliente: Cliente) -> dict:
    from apps.comercial.models import PedidoVenda, Proposta
    from apps.financeiro.models import TituloFinanceiro
    from apps.fiscal.models import NFeSaida

    from .serializers import ClienteEmpresaSerializer

    ids = _ids_empresas(request)
    propostas = _filtrar_empresa(
        Proposta.objects.filter(cliente=cliente), 'empresa_emitente', ids,
    )
    pedidos = _filtrar_empresa(
        PedidoVenda.objects.filter(cliente=cliente), 'empresa_emitente', ids,
    )
    nfes = _filtrar_empresa(
        NFeSaida.objects.filter(cliente=cliente), 'empresa_emitente', ids,
    )
    titulos = _filtrar_empresa(
        TituloFinanceiro.objects.filter(cliente=cliente, tipo='RECEBER'),
        'empresa', ids,
    )
    fin = _titulos_resumo(titulos)
    limite = cliente.limite_credito or ZERO
    ultima_nfe = nfes.order_by('-data').first()
    total_vendido = nfes.filter(
        status_emissao_sefaz='AUTORIZADA_PRODUCAO',
    ).aggregate(v=Sum('valor_total'))['v'] or ZERO

    kpis = [
        _kpi('A receber em aberto', _moeda(fin['aberto']),
             f"{fin['aberto_qtd']} título(s)", 'moeda',
             f'/financeiro/contas-receber?cliente={cliente.pk}&com_saldo_aberto=1'),
        _kpi('Vencido', _moeda(fin['vencido']),
             f"{fin['vencido_qtd']} título(s) vencido(s)", 'moeda',
             f'/financeiro/contas-receber?cliente={cliente.pk}&vencimento=vencidos'),
        _kpi(
            'Limite de crédito',
            _moeda(limite) if limite > 0 else 'Sem limite definido',
            (
                f"usado {_moeda(fin['aberto'])} · livre "
                f"{_moeda(max(limite - fin['aberto'], ZERO))}"
                if limite > 0 else 'defina no cadastro ou por empresa'
            ),
            'moeda' if limite > 0 else 'texto',
        ),
        _kpi('Total vendido (NF-e autorizada)', _moeda(total_vendido),
             f"{nfes.count()} NF-e de saída", 'moeda',
             f'/nfe-saida?cliente_id={cliente.pk}'),
        _kpi('Última NF-e', _data(ultima_nfe.data) if ultima_nfe else '—',
             f"NF-e {ultima_nfe.numero_nfe or ultima_nfe.numero}" if ultima_nfe else 'nenhuma NF-e',
             'data'),
        _kpi('Propostas / pedidos', f"{propostas.count()} / {pedidos.count()}",
             'propostas e pedidos de venda', 'texto',
             f'/pedidos-venda?cliente_id={cliente.pk}'),
    ]

    listas = [
        {'titulo': 'Propostas recentes', 'rota_todas': f'/propostas?cliente_id={cliente.pk}', 'linhas': [
            _linha(f"Proposta {p.numero}", p.status, p.valor_total, p.data,
                   p.status, f'/propostas/{p.pk}')
            for p in propostas.order_by('-data', '-id')[:5]
        ]},
        {'titulo': 'Pedidos de venda recentes', 'rota_todas': f'/pedidos-venda?cliente_id={cliente.pk}', 'linhas': [
            _linha(f"Pedido {p.numero}", p.status, p.valor_total, p.data,
                   p.status, f'/pedidos-venda/{p.pk}')
            for p in pedidos.order_by('-data', '-id')[:5]
        ]},
        {'titulo': 'NF-e de saída recentes', 'rota_todas': f'/nfe-saida?cliente_id={cliente.pk}', 'linhas': [
            _linha(
                f"NF-e {n.numero_nfe or n.numero}",
                n.status_emissao_sefaz or n.status or '',
                n.valor_total, n.data, n.status_emissao_sefaz or '',
                f'/nfe-saida/{n.pk}',
            )
            for n in nfes.order_by('-data', '-id')[:5]
        ]},
        {'titulo': 'Títulos a receber recentes', 'rota_todas': f'/financeiro/contas-receber?cliente={cliente.pk}', 'linhas': [
            _linha(f"Título {t.numero}", t.descricao or t.origem_descricao or '',
                   t.valor_aberto, t.data_vencimento, t.status,
                   f'/financeiro/titulos/{t.pk}?tipo=RECEBER')
            for t in titulos.order_by('-data_vencimento', '-id')[:5]
        ]},
        {'titulo': 'Contatos', 'linhas': [
            _linha(c.nome, ' · '.join(x for x in [
                c.tipo, c.telefone or c.celular, c.email,
                'principal' if c.principal else '',
                'recebe NF-e' if c.recebe_documentos_fiscais else '',
            ] if x))
            for c in cliente.contatos.all()[:10]
        ]},
        {'titulo': 'Endereços de entrega', 'linhas': [
            _linha(e.identificacao or 'Entrega', _endereco(e))
            for e in cliente.enderecos_entrega.all()[:10]
        ]},
    ]
    return {
        'tipo': 'cliente', 'id': cliente.pk, 'nome': cliente.razao_social,
        'kpis': kpis, 'secoes': _secoes_comuns(cliente),
        'listas': [l for l in listas if l['linhas']],
        'vinculos_empresa': _vinculos(cliente, ClienteEmpresaSerializer),
        'relacoes': _relacoes(cliente),
    }


def _fornecedor_360(request, fornecedor: Fornecedor) -> dict:
    from apps.comercial.models import PedidoCompra
    from apps.financeiro.models import TituloFinanceiro
    from apps.fiscal.models import NFeEntrada

    from .serializers import FornecedorEmpresaSerializer

    ids = _ids_empresas(request)
    compras = _filtrar_empresa(
        PedidoCompra.objects.filter(fornecedor=fornecedor), 'empresa', ids,
    )
    entradas = _filtrar_empresa(
        NFeEntrada.objects.filter(fornecedor=fornecedor),
        'empresa_destinataria', ids,
    )
    titulos = _filtrar_empresa(
        TituloFinanceiro.objects.filter(fornecedor=fornecedor, tipo='PAGAR'),
        'empresa', ids,
    )
    fin = _titulos_resumo(titulos)
    ultima = entradas.order_by('-data').first()
    total_comprado = entradas.aggregate(v=Sum('valor_total'))['v'] or ZERO
    avaliacoes = fornecedor.avaliacoes.all()
    media = None
    if avaliacoes.exists():
        medias = [a.media for a in avaliacoes if a.media]
        media = sum(medias) / len(medias) if medias else None

    kpis = [
        _kpi('A pagar em aberto', _moeda(fin['aberto']),
             f"{fin['aberto_qtd']} título(s)", 'moeda',
             f'/financeiro/contas-pagar?fornecedor={fornecedor.pk}&com_saldo_aberto=1'),
        _kpi('Vencido', _moeda(fin['vencido']),
             f"{fin['vencido_qtd']} título(s) vencido(s)", 'moeda',
             f'/financeiro/contas-pagar?fornecedor={fornecedor.pk}&vencimento=vencidos'),
        _kpi('Total comprado (NF-e entrada)', _moeda(total_comprado),
             f"{entradas.count()} NF-e de entrada", 'moeda',
             f'/nfe-entrada?fornecedor_id={fornecedor.pk}'),
        _kpi('Última compra', _data(ultima.data) if ultima else '—',
             f"NF-e {ultima.numero}" if ultima else 'nenhuma entrada', 'data'),
        _kpi('Pedidos de compra', compras.count(),
             f"prazo {fornecedor.prazo_entrega} dia(s)" if fornecedor.prazo_entrega else 'sem prazo definido',
             'numero', f'/pedidos-compra?fornecedor_id={fornecedor.pk}'),
        _kpi('Avaliação', f'{media:.1f}' if media is not None else 'Sem avaliação',
             f"{avaliacoes.count()} avaliação(ões)", 'texto'),
    ]
    listas = [
        {'titulo': 'Pedidos de compra recentes', 'rota_todas': f'/pedidos-compra?fornecedor_id={fornecedor.pk}', 'linhas': [
            _linha(f"Pedido {p.numero}", p.status, p.valor_total, p.data,
                   p.status, f'/pedidos-compra/{p.pk}')
            for p in compras.order_by('-data', '-id')[:5]
        ]},
        {'titulo': 'NF-e de entrada recentes', 'rota_todas': f'/nfe-entrada?fornecedor_id={fornecedor.pk}', 'linhas': [
            _linha(f"NF-e {n.numero}", n.status_operacional or '',
                   n.valor_total, n.data, n.status_operacional or '',
                   f'/nfe-entrada/{n.pk}/conferencia')
            for n in entradas.order_by('-data', '-id')[:5]
        ]},
        {'titulo': 'Títulos a pagar recentes', 'rota_todas': f'/financeiro/contas-pagar?fornecedor={fornecedor.pk}', 'linhas': [
            _linha(f"Título {t.numero}", t.descricao or '',
                   t.valor_aberto, t.data_vencimento, t.status,
                   f'/financeiro/titulos/{t.pk}?tipo=PAGAR')
            for t in titulos.order_by('-data_vencimento', '-id')[:5]
        ]},
        {'titulo': 'Avaliações', 'linhas': [
            _linha(
                f'Qualidade {a.qualidade} · Prazo {a.prazo} · Preço {a.preco}',
                a.observacao or '', None,
                a.criado_em.date() if a.criado_em else None,
            )
            for a in avaliacoes.order_by('-criado_em')[:5]
        ]},
    ]
    return {
        'tipo': 'fornecedor', 'id': fornecedor.pk,
        'nome': fornecedor.razao_social,
        'kpis': kpis, 'secoes': _secoes_comuns(fornecedor),
        'listas': [l for l in listas if l['linhas']],
        'vinculos_empresa': _vinculos(fornecedor, FornecedorEmpresaSerializer),
        'relacoes': _relacoes(fornecedor),
    }


def _transportadora_360(request, transp: Transportadora) -> dict:
    from apps.fiscal.models import CTeHistoricoImportado, NFeSaida

    from .serializers import TransportadoraEmpresaSerializer

    ids = _ids_empresas(request)
    nfes = _filtrar_empresa(
        NFeSaida.objects.filter(transportadora=transp),
        'empresa_emitente', ids,
    )
    ctes = _filtrar_empresa(
        CTeHistoricoImportado.objects.filter(transportadora=transp),
        'empresa_tomadora', ids,
    )
    ultima = nfes.order_by('-data').first()
    frete_cte = ctes.aggregate(v=Sum('valor_total_servico'))['v'] or ZERO

    kpis = [
        _kpi('NF-e transportadas', nfes.count(),
             f"última em {_data(ultima.data)}" if ultima else 'nenhuma NF-e',
             'numero', f'/nfe-saida?transportadora_id={transp.pk}'),
        _kpi('CT-e vinculados', ctes.count(), 'base importada', 'numero',
             f'/cte-historico-importado?transportadora_id={transp.pk}'),
        _kpi('Frete em CT-e', _moeda(frete_cte), 'soma dos CT-e', 'moeda'),
        _kpi('Valor/km', _moeda(transp.valor_km) if transp.valor_km else '—',
             'padrão do cadastro', 'moeda' if transp.valor_km else 'texto'),
        _kpi('Placa padrão',
             '/'.join(x for x in [transp.placa_padrao, transp.uf_placa] if x) or '—',
             '', 'texto'),
        _kpi('Clientes com esta padrão',
             Cliente.objects.filter(transportadora_padrao=transp).count()
             + Fornecedor.objects.filter(transportadora_padrao=transp).count(),
             'clientes + fornecedores'),
    ]
    listas = [
        {'titulo': 'NF-e recentes transportadas', 'rota_todas': f'/nfe-saida?transportadora_id={transp.pk}', 'linhas': [
            _linha(f"NF-e {n.numero_nfe or n.numero}",
                   n.cliente.razao_social if n.cliente_id else '',
                   n.valor_total, n.data, n.status_emissao_sefaz or '',
                   f'/nfe-saida/{n.pk}')
            for n in nfes.select_related('cliente').order_by('-data', '-id')[:5]
        ]},
        {'titulo': 'CT-e recentes', 'rota_todas': f'/cte-historico-importado?transportadora_id={transp.pk}', 'linhas': [
            _linha(f"CT-e {c.numero}", c.status_documento or '',
                   c.valor_total_servico,
                   c.dh_emissao.date() if c.dh_emissao else None,
                   c.status_documento or '',
                   f'/cte-historico-importado?id={c.pk}')
            for c in ctes.order_by('-dh_emissao', '-id')[:5]
        ]},
    ]
    return {
        'tipo': 'transportadora', 'id': transp.pk, 'nome': transp.razao_social,
        'kpis': kpis, 'secoes': _secoes_comuns(transp),
        'listas': [l for l in listas if l['linhas']],
        'vinculos_empresa': _vinculos(transp, TransportadoraEmpresaSerializer),
        'relacoes': _relacoes(transp),
    }


def _empresa_360(request, empresa: Empresa) -> dict:
    from apps.contabil.models import LancamentoContabil, ObrigacaoSped
    from apps.core.models import UsuarioEmpresaAcesso
    from apps.financeiro.models import TituloFinanceiro
    from apps.fiscal.models import NFeEntrada, NFeSaida

    hoje = timezone.localdate()
    filiais = empresa.filiais.all() if empresa.eh_matriz else Empresa.objects.none()
    saidas = NFeSaida.objects.filter(empresa_emitente=empresa)
    entradas = NFeEntrada.objects.filter(empresa_destinataria=empresa)
    titulos = TituloFinanceiro.objects.filter(empresa=empresa)
    receber = _titulos_resumo(titulos.filter(tipo='RECEBER'))
    pagar = _titulos_resumo(titulos.filter(tipo='PAGAR'))
    obrigacoes_pendentes = ObrigacaoSped.objects.filter(
        empresa=empresa,
    ).exclude(status='ENTREGUE')
    dias_cert = (
        (empresa.certificado_validade - hoje).days
        if empresa.certificado_validade else None
    )

    kpis = [
        _kpi('Tipo', 'Filial' if empresa.eh_filial else 'Matriz',
             f"{filiais.count()} filial(is)" if empresa.eh_matriz else
             f"matriz: {empresa.empresa_pai.razao_social if empresa.empresa_pai else '—'}",
             'texto'),
        _kpi('Certificado A1',
             _data(empresa.certificado_validade) or 'Sem validade registrada',
             (f'vence em {dias_cert} dia(s)' if dias_cert is not None and dias_cert >= 0
              else f'vencido há {-dias_cert} dia(s)' if dias_cert is not None
              else 'confira o certificado'),
             'data'),
        _kpi('A receber em aberto', _moeda(receber['aberto']),
             f"{receber['vencido_qtd']} vencido(s)", 'moeda',
             '/financeiro/contas-receber?com_saldo_aberto=1'),
        _kpi('A pagar em aberto', _moeda(pagar['aberto']),
             f"{pagar['vencido_qtd']} vencido(s)", 'moeda',
             '/financeiro/contas-pagar?com_saldo_aberto=1'),
        _kpi('NF-e saída / entrada', f"{saidas.count()} / {entradas.count()}",
             'documentos da empresa', 'texto'),
        _kpi('Obrigações SPED pendentes', obrigacoes_pendentes.count(),
             f"{obrigacoes_pendentes.filter(prazo__lt=hoje).count()} vencida(s)",
             'numero', f'/contabil/sped?empresa={empresa.pk}'),
    ]
    listas = [
        {'titulo': 'Filiais', 'linhas': [
            _linha(f.razao_social, _mascarar_cnpj(f.cnpj), None, None,
                   'Ativa' if f.ativo else 'Inativa',
                   f'/empresas/{f.pk}/editar')
            for f in filiais.order_by('cnpj')[:20]
        ]},
        {'titulo': 'Usuários com acesso', 'rota_todas': f'/administracao/acessos?empresa={empresa.pk}', 'linhas': [
            _linha(
                a.usuario.get_full_name() or a.usuario.username,
                f"{a.papel} · {', '.join(a.modulos or []) or 'módulos do grupo'}",
                None, None, 'Ativo' if a.ativo else 'Inativo',
                f'/administracao/acessos?empresa={empresa.pk}&usuario={a.usuario_id}',
            )
            for a in UsuarioEmpresaAcesso.objects.filter(empresa=empresa)
            .select_related('usuario')[:20]
        ]},
        {'titulo': 'Obrigações SPED recentes', 'rota_todas': f'/contabil/sped?empresa={empresa.pk}', 'linhas': [
            _linha(o.get_tipo_display(), o.competencia, None, o.prazo,
                   o.get_status_display(), f'/contabil/sped?empresa={empresa.pk}')
            for o in ObrigacaoSped.objects.filter(empresa=empresa)
            .order_by('-ano', '-mes')[:5]
        ]},
        {'titulo': 'Lançamentos contábeis recentes', 'rota_todas': '/contabil/lancamentos', 'linhas': [
            _linha(l.historico, l.numero, l.valor_total, l.data,
                   l.get_status_display(), f'/contabil/lancamentos/{l.pk}')
            for l in LancamentoContabil.objects.filter(empresa=empresa)
            .order_by('-data', '-id')[:5]
        ]},
    ]
    secoes = _secoes_comuns(empresa, fiscal_extra=[
        {'titulo': 'Fiscal', 'itens': [
            {'rotulo': 'Ambiente NF-e', 'valor': empresa.get_nfe_ambiente_display()},
            {'rotulo': 'Raiz do CNPJ', 'valor': empresa.raiz_cnpj or '—'},
            {'rotulo': 'Sufixo', 'valor': f"/{empresa.sufixo_cnpj}" if empresa.sufixo_cnpj else '—'},
            {'rotulo': 'Site', 'valor': empresa.site or '—'},
        ]},
    ])
    return {
        'tipo': 'empresa', 'id': empresa.pk, 'nome': empresa.razao_social,
        'kpis': kpis, 'secoes': secoes,
        'listas': [l for l in listas if l['linhas']],
        'vinculos_empresa': [],
        'relacoes': _relacoes(empresa),
    }


def montar_visao_360(request, obj) -> dict:
    if isinstance(obj, Cliente):
        return _cliente_360(request, obj)
    if isinstance(obj, Fornecedor):
        return _fornecedor_360(request, obj)
    if isinstance(obj, Transportadora):
        return _transportadora_360(request, obj)
    if isinstance(obj, Empresa):
        return _empresa_360(request, obj)
    return {
        'tipo': obj.__class__.__name__.lower(), 'id': obj.pk,
        'nome': str(obj), 'kpis': [], 'secoes': [], 'listas': [],
        'vinculos_empresa': [], 'relacoes': _relacoes(obj),
    }
