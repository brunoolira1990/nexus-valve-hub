"""Termos jurídicos do contrato de representação comercial (Módulo 6).

Gera o texto do modelo de contrato (Lei nº 4.886/65) preenchido a
partir dos dados cadastrados do contrato: partes, objeto,
território/UFs, exclusividade, não-circunvenção/proteção da
carteira de clientes, comissão, dia de pagamento,
vigência/renovação, rescisão e foro.

É um MODELO PADRÃO para impressão/assinatura — não é parecer
jurídico e deve ser revisado pelo jurídico/contador antes do uso.
"""

from __future__ import annotations

from decimal import Decimal

AVISO_MODELO = (
    'Modelo padrão gerado automaticamente a partir dos dados do contrato '
    'cadastrado no ERP. Não constitui parecer jurídico; revise com '
    'advogado/contador antes de assinar.'
)

_BASE_LABELS = {
    'VALOR_PRODUTOS': 'valor dos produtos faturados',
    'VALOR_TOTAL_NF': 'valor total da nota fiscal',
    'VALOR_LIQUIDO_SEM_IPI': 'valor líquido sem IPI',
    'VALOR_LIQUIDO_SEM_IMPOSTOS': 'valor líquido sem impostos',
    'FORMULA_CUSTOMIZADA': 'base composta conforme parâmetros da versão contratual',
}


def _fmt_data(valor) -> str:
    return valor.strftime('%d/%m/%Y') if valor else '____/____/________'


def _fmt_cnpj(valor) -> str:
    digitos = ''.join(c for c in str(valor or '') if c.isalnum()).upper()
    if len(digitos) != 14:
        return str(valor or '').strip() or 'a preencher'
    return (
        f'{digitos[:2]}.{digitos[2:5]}.{digitos[5:8]}/'
        f'{digitos[8:12]}-{digitos[12:]}'
    )


def _fmt_percentual(valor) -> str:
    if valor is None:
        return '____%'
    texto = f'{Decimal(valor):.2f}'.replace('.', ',').rstrip('0').rstrip(',')
    return f'{texto}%'


def _endereco(obj, *, campos=('logradouro', 'numero', 'bairro', 'cidade', 'uf', 'cep')) -> str:
    partes = [str(getattr(obj, c, '') or '').strip() for c in campos]
    partes = [p for p in partes if p]
    return ', '.join(partes) if partes else 'endereço a preencher'


def gerar_termos_juridicos_contrato(contrato) -> dict:
    empresa = contrato.empresa
    representada = contrato.representada
    versao = (
        contrato.versoes.filter(status='VIGENTE').order_by('-versao').first()
        or contrato.versoes.order_by('-versao').first()
    )
    territorio = contrato.territorio_automatico or contrato.territorio or 'a definir'
    ufs = ', '.join(sorted(contrato.estados.values_list('sigla', flat=True))) or (
        ', '.join(contrato.ufs_atendidas or []) or 'a definir'
    )
    objeto = (contrato.objeto or '').strip() or 'produtos e serviços da representada'
    exclusividade_txt = (
        'com exclusividade no território e nas linhas do objeto, vedada a '
        'nomeação de outro representante para a mesma área e linhas durante '
        'a vigência'
        if contrato.exclusividade
        else 'sem exclusividade, podendo a representada nomear outros '
        'representantes para o mesmo território e linhas'
    )
    aliquota = versao.aliquota_comissao_padrao if versao else None
    base = _BASE_LABELS.get(
        getattr(versao, 'base_calculo_comissao', '') or '',
        'valor dos produtos faturados',
    )
    dia_pagamento = getattr(versao, 'dia_fixo_pagamento', None) or 10
    vigencia_inicio = getattr(versao, 'vigencia_inicio', None)
    vigencia_fim = getattr(versao, 'vigencia_fim', None)
    if vigencia_fim:
        prazo_txt = (
            f'vigência de {_fmt_data(vigencia_inicio)} a {_fmt_data(vigencia_fim)}'
        )
    else:
        prazo_txt = f'vigência a partir de {_fmt_data(vigencia_inicio)}, por prazo indeterminado'
    if contrato.renovacao_automatica:
        renovacao_txt = (
            f' Renovação automática por períodos sucessivos de '
            f'{contrato.renovacao_prazo_meses or "____"} meses, salvo manifestação '
            f'contrária de qualquer das partes com a antecedência do aviso prévio.'
        )
    else:
        renovacao_txt = ' Renovação somente por aditivo escrito assinado pelas partes.'
    aviso = contrato.aviso_previo_rescisao_dias or 30
    foro = (contrato.foro or '').strip() or 'comarca do domicílio do representante'
    rescisao_extra = (contrato.condicoes_rescisao or '').strip()

    clausulas = [
        (
            'Cláusula 1ª — Qualificação das partes',
            f'REPRESENTADA: {representada.razao_social}, inscrita no CNPJ sob o '
            f'nº {_fmt_cnpj(representada.cnpj)}, com sede em {_endereco(representada)}. '
            f'REPRESENTANTE: {empresa.razao_social}, inscrita no CNPJ sob o '
            f'nº {_fmt_cnpj(empresa.cnpj)}, com sede em {_endereco(empresa)}. As partes '
            f'celebram o presente Contrato de Representação Comercial, regido '
            f'pela Lei nº 4.886, de 9 de dezembro de 1965, e alterações.',
        ),
        (
            'Cláusula 2ª — Objeto',
            f'O presente contrato tem por objeto a representação comercial, '
            f'pelo REPRESENTANTE, dos seguintes produtos e/ou serviços da '
            f'REPRESENTADA: {objeto}. O REPRESENTANTE atuará na intermediação '
            f'de negócios mercantis, agenciando pedidos junto a clientes, sem '
            f'vínculo empregatício com a REPRESENTADA.',
        ),
        (
            'Cláusula 3ª — Território',
            f'A representação será exercida no seguinte território: '
            f'{territorio} (UFs: {ufs}). Pedidos originados fora do território '
            f'somente gerarão comissão quando expressamente aceitos pela '
            f'REPRESENTADA.',
        ),
        (
            'Cláusula 4ª — Exclusividade',
            f'A representação é exercida {exclusividade_txt}.',
        ),
        (
            'Cláusula 5ª — Obrigações do representante',
            'Compete ao REPRESENTANTE: (a) promover os produtos/serviços da '
            'REPRESENTADA no território, com diligência e boa-fé; (b) '
            'transmitir os pedidos com as informações completas do cliente, '
            'preços e condições; (c) não conceder descontos, prazos ou '
            'condições fora dos parâmetros autorizados; (d) manter sigilo '
            'sobre informações comerciais recebidas; (e) prestar contas das '
            'atividades quando solicitado; (f) manter regular seu registro '
            'profissional e sua situação fiscal.',
        ),
        (
            'Cláusula 6ª — Obrigações da representada',
            'Compete à REPRESENTADA: (a) fornecer tabelas de preços, '
            'catálogos, amostras e informações técnicas atualizadas; (b) '
            'manifestar-se sobre a aceitação dos pedidos nos prazos '
            'combinados; (c) faturar e entregar os pedidos aceitos; (d) '
            'pagar pontualmente as comissões devidas; (e) respeitar a '
            'cláusula de não-circunvenção e proteção da carteira de '
            'clientes prevista neste contrato, abstendo-se de contatar ou '
            'vender diretamente aos clientes do REPRESENTANTE sem aviso '
            'prévio e por escrito.',
        ),
        (
            'Cláusula 7ª — Não-circunvenção e proteção da carteira de clientes',
            'É vedado à REPRESENTADA, diretamente ou por interposta pessoa, '
            'empresa do mesmo grupo econômico, outro representante ou canal '
            'de venda próprio, contatar, negociar, ofertar ou vender aos '
            'clientes atendidos, captados ou prospectados pelo REPRESENTANTE '
            'no território, sem aviso prévio e por escrito ao REPRESENTANTE. '
            'Consideram-se clientes protegidos aqueles constantes da '
            'carteira do REPRESENTANTE, os por ele apresentados à '
            'REPRESENTADA e os que tenham recebido proposta, cotação ou '
            'atendimento por sua intermediação. '
            '§ 1º Qualquer venda direta ou indireta da REPRESENTADA a '
            'cliente protegido, ainda que sem a participação do '
            'REPRESENTANTE e ainda que formalizada por outro canal, gerará '
            'comissão integral ao REPRESENTANTE, no mesmo percentual e '
            'sobre a mesma base previstos neste contrato, como se o negócio '
            'tivesse sido por ele intermediado, devida no mesmo prazo de '
            'pagamento das demais comissões. '
            '§ 2º É vedado à REPRESENTADA desviar pedidos originados na '
            'atuação do REPRESENTANTE, oferecer ao cliente protegido '
            'condições destinadas a excluir a intermediação do '
            'REPRESENTANTE ou induzi-lo a contratar diretamente, bem como '
            'utilizar, para venda direta, cadastros, contatos, históricos e '
            'informações de clientes obtidos por meio do REPRESENTANTE. '
            '§ 3º As vedações desta cláusula vigoram durante toda a '
            'vigência do contrato e pelo prazo de 24 (vinte e quatro) '
            'meses após o seu término, por qualquer motivo, em relação aos '
            'clientes protegidos atendidos nos 24 (vinte e quatro) meses '
            'anteriores ao término. '
            '§ 4º O descumprimento desta cláusula constitui descumprimento '
            'grave e justa causa para a rescisão do contrato pelo '
            'REPRESENTANTE, inclusive por quebra direta ou indireta da '
            'exclusividade quando pactuada (art. 36, alínea "b", da Lei '
            'nº 4.886/65), sem prejuízo do pagamento das comissões sobre '
            'todas as vendas diretas comprovadas a clientes protegidos, da '
            'indenização prevista no art. 34 da mesma lei e de perdas e '
            'danos. '
            '§ 5º Se o cliente protegido procurar diretamente a '
            'REPRESENTADA, por qualquer canal, para pedir cotação, negociar '
            'ou comprar sem a intermediação do REPRESENTANTE, a REPRESENTADA '
            'fica obrigada a avisar o REPRESENTANTE imediatamente, e no '
            'máximo em 1 (um) dia útil, e a repassar-lhe o atendimento, '
            'abstendo-se de cotar, negociar ou fechar a venda sem o '
            'conhecimento e a participação do REPRESENTANTE. O REPRESENTANTE '
            'tem o direito de saber de toda e qualquer tratativa direta '
            'entre a REPRESENTADA e cliente de sua carteira ou território, '
            'ainda que iniciada pelo próprio cliente. Se, mesmo assim, a '
            'venda for fechada diretamente, será devida comissão integral '
            'ao REPRESENTANTE, nos termos do § 1º desta cláusula. '
            '§ 6º A REPRESENTADA obriga-se, ainda, a comunicar ao '
            'REPRESENTANTE, em até 5 (cinco) dias úteis, qualquer outro '
            'contato, pedido ou venda direta envolvendo cliente protegido, '
            'bem como a franquear, quando solicitado, os documentos '
            'necessários à conferência das comissões devidas por força '
            'desta cláusula.',
        ),
        (
            'Cláusula 8ª — Comissão e pagamento',
            f'Pelos negócios intermediados e faturados, a REPRESENTADA pagará '
            f'ao REPRESENTANTE comissão de {_fmt_percentual(aliquota)} sobre o '
            f'{base}, apurada por fechamento mensal de comissões. O pagamento '
            f'será feito até o dia {dia_pagamento} do mês seguinte ao da '
            f'competência, mediante apresentação da nota fiscal de serviços '
            f'(NFS-e) pelo REPRESENTANTE, observadas as retenções tributárias '
            f'cabíveis. Devoluções e cancelamentos de pedidos faturados '
            f'ensejarão o estorno proporcional da comissão correspondente, '
            f'na forma da lei e dos parâmetros da versão contratual vigente.',
        ),
        (
            'Cláusula 9ª — Prazo, vigência e renovação',
            f'Este contrato tem {prazo_txt}.{renovacao_txt}',
        ),
        (
            'Cláusula 10ª — Rescisão, aviso prévio e indenização',
            f'Qualquer das partes poderá rescindir este contrato, sem justa '
            f'causa, mediante aviso prévio escrito de {aviso} dias, observadas '
            f'as hipóteses de rescisão por justa causa previstas nos arts. 35 '
            f'e 36 da Lei nº 4.886/65. Na rescisão sem justo motivo, fora dos '
            f'casos legais de exclusão, será devida ao REPRESENTANTE a '
            f'indenização prevista no art. 34 da Lei nº 4.886/65, não '
            f'inferior a 1/12 (um doze avos) do total da retribuição auferida '
            f'durante o exercício da representação, além das comissões '
            f'vencidas e das relativas a pedidos pendentes, na forma da lei.'
            + (f' Condições específicas pactuadas: {rescisao_extra}' if rescisao_extra else ''),
        ),
        (
            'Cláusula 11ª — Confidencialidade',
            'As partes manterão sigilo sobre informações comerciais, '
            'técnicas, preços, clientes e estratégias a que tiverem acesso '
            'em razão deste contrato, durante sua vigência e após seu '
            'término, bem como observarão a legislação de proteção de dados '
            'pessoais aplicável (Lei nº 13.709/2018 — LGPD).',
        ),
        (
            'Cláusula 12ª — Disposições gerais e foro',
            'Alterações deste contrato somente terão validade por aditivo '
            'escrito assinado pelas partes. A tolerância de uma parte quanto '
            'ao descumprimento de obrigação da outra não implicará renúncia '
            f'de direitos. Fica eleito o foro de {foro} para dirimir '
            'quaisquer controvérsias oriundas deste contrato, com renúncia '
            'a qualquer outro, por mais privilegiado que seja.',
        ),
    ]

    titulo = (
        f'CONTRATO DE REPRESENTAÇÃO COMERCIAL Nº {contrato.numero} — '
        f'{representada.razao_social} x {empresa.razao_social}'
    )
    assinatura = (
        f'E, por estarem justas e contratadas, as partes assinam o presente '
        f'instrumento em {_fmt_data(contrato.data_assinatura)}.\n\n'
        f'REPRESENTADA: {representada.razao_social} (CNPJ {_fmt_cnpj(representada.cnpj)})\n'
        f'Assinatura: ________________________________________\n\n'
        f'REPRESENTANTE: {empresa.razao_social} (CNPJ {_fmt_cnpj(empresa.cnpj)})\n'
        f'Assinatura: ________________________________________\n\n'
        f'Testemunhas:\n1) ________________________________________  CPF: ________________\n'
        f'2) ________________________________________  CPF: ________________'
    )
    texto = '\n\n'.join(
        [titulo, AVISO_MODELO]
        + [f'{nome}\n{corpo}' for nome, corpo in clausulas]
        + [assinatura]
    )
    return {
        'contrato': contrato.id,
        'numero': contrato.numero,
        'titulo': titulo,
        'aviso': AVISO_MODELO,
        'clausulas': [
            {'titulo': nome, 'texto': corpo} for nome, corpo in clausulas
        ],
        'assinatura': assinatura,
        'texto': texto,
    }


def gerar_pdf_termos_juridicos_contrato(contrato) -> bytes:
    """PDF A4 dos termos jurídicos, pronto para baixar/assinar.

    Mesmo padrão dos demais PDFs do ERP (ReportLab +
    ``build_nexus_pdf_bytes``: rodapé com número do contrato, data de
    geração e página X de Y). Tipografia serifada e texto justificado,
    como a página de termos; o aviso de modelo fica só na tela (a
    versão impressa/assinada não o carrega).
    """
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepTogether, Paragraph, Spacer

    from apps.core.pdf.base import build_nexus_pdf_bytes
    from apps.core.pdf.formatters import p_cell

    termos = gerar_termos_juridicos_contrato(contrato)

    st_titulo = ParagraphStyle(
        'CtrTitulo', fontName='Times-Bold', fontSize=14, leading=18,
        alignment=TA_CENTER, textColor=colors.HexColor('#0f172a'),
    )
    st_subtitulo = ParagraphStyle(
        'CtrSubtitulo', fontName='Times-Italic', fontSize=10.5, leading=14,
        alignment=TA_CENTER, textColor=colors.HexColor('#475569'),
    )
    st_clausula_titulo = ParagraphStyle(
        'CtrClausulaTitulo', fontName='Times-Bold', fontSize=11.5, leading=15,
        alignment=TA_LEFT, textColor=colors.HexColor('#0f172a'),
        spaceBefore=5 * mm, spaceAfter=1.2 * mm, keepWithNext=True,
    )
    st_corpo = ParagraphStyle(
        'CtrCorpo', fontName='Times-Roman', fontSize=11, leading=15.5,
        alignment=TA_JUSTIFY, textColor=colors.HexColor('#111827'),
    )
    st_assinatura = ParagraphStyle(
        'CtrAssinatura', fontName='Times-Roman', fontSize=11, leading=16,
        alignment=TA_LEFT, textColor=colors.HexColor('#111827'),
    )

    def _story():
        elementos = [
            p_cell(termos['titulo'], st_titulo),
            Spacer(1, 2 * mm),
            p_cell(
                'Representação comercial regida pela Lei nº 4.886, de 9 de '
                'dezembro de 1965, e alterações.',
                st_subtitulo,
            ),
        ]
        for clausula in termos['clausulas']:
            elementos.append(p_cell(clausula['titulo'], st_clausula_titulo))
            elementos.append(p_cell(clausula['texto'], st_corpo))
        elementos.append(Spacer(1, 8 * mm))
        elementos.append(
            KeepTogether([p_cell(termos['assinatura'], st_assinatura)])
        )
        return elementos

    return build_nexus_pdf_bytes(
        meta_title=f'Contrato de Representação Comercial {contrato.numero}',
        meta_subject='Termos jurídicos do contrato de representação (Lei nº 4.886/65)',
        story_builder=_story,
        footer_document_kind=f'Contrato de Representação Comercial {contrato.numero}',
        footer_usage_tag='termos jurídicos — Lei nº 4.886/65',
    )
