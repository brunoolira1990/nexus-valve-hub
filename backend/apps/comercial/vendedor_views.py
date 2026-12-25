from datetime import date

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin

from .models import CarteiraCliente, Vendedor
from .serializers import CarteiraClienteSerializer, VendedorSerializer
from .vendedor_externo import relatorio_comissoes, vendedor_externo_do_usuario

User = get_user_model()


class VendedorViewSet(EmpresaEscopoMixin, viewsets.ModelViewSet):
    """Vendedores (Onda 2, M4): carteira, comissões e recorte externo.

    - Escopo de empresa (M1) + módulo comercial (M2) via mixin.
    - Vendedor externo vinculado: lista/retrieve só ele mesmo, sem
      escrita no cadastro nem na carteira; comissões só as dele.
    """

    rbac_modulo = 'comercial'
    empresa_campo = 'empresa'
    queryset = Vendedor.objects.select_related('usuario', 'empresa').all()
    serializer_class = VendedorSerializer

    def _externo(self):
        return vendedor_externo_do_usuario(getattr(self.request, 'user', None))

    def get_queryset(self):
        # Vendedor sem empresa definida vale para todas (cadastro antigo):
        # sem isto ele some da tela de comissões com uma empresa ativa.
        qs = self.aplicar_escopo_empresa_compartilhado(
            Vendedor.objects.select_related('usuario', 'empresa').all()
        ).order_by('nome')
        externo = self._externo()
        if externo is not None:
            return qs.filter(pk=externo.pk)
        if self.request.query_params.get('ativo') in ('1', 'true', 'True'):
            qs = qs.filter(ativo=True)
        tipo = (self.request.query_params.get('tipo') or '').strip().upper()
        if tipo in (Vendedor.Tipo.INTERNO, Vendedor.Tipo.EXTERNO):
            qs = qs.filter(tipo=tipo)
        search = (self.request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(nome__icontains=search)
                | Q(codigo__icontains=search)
                | Q(email__icontains=search),
            )
        limit = self.request.query_params.get('limit')
        if limit:
            try:
                qs = qs[: max(1, min(int(limit), 100))]
            except (TypeError, ValueError):
                pass
        return qs

    def _bloquear_escrita_externo(self):
        if self._externo() is not None:
            raise PermissionDenied(
                'Vendedor externo não altera o cadastro nem a carteira.',
            )

    def perform_create(self, serializer):
        self._bloquear_escrita_externo()
        serializer.save()

    def perform_update(self, serializer):
        self._bloquear_escrita_externo()
        serializer.save()

    def perform_destroy(self, instance):
        self._bloquear_escrita_externo()
        instance.delete()

    @action(detail=False, methods=['get'], url_path='vinculado')
    def vinculado(self, request):
        """Vendedor ativo vinculado ao usuário autenticado (default em nova proposta)."""
        if not request.user.is_authenticated:
            return Response(None)
        from apps.cadastros.colaborador_sync import sincronizar_vendedor_colaborador
        from apps.cadastros.models import Colaborador

        colab = (
            Colaborador.objects.filter(usuario=request.user, ativo=True, eh_vendedor=True)
            .order_by('pk')
            .first()
        )
        if colab:
            v = sincronizar_vendedor_colaborador(colab) or Vendedor.objects.filter(
                colaborador=colab, ativo=True,
            ).first()
            if v:
                return Response(VendedorSerializer(v).data)
        v = Vendedor.objects.filter(usuario=request.user, ativo=True).order_by('pk').first()
        if not v:
            return Response(None)
        return Response(VendedorSerializer(v).data)

    @action(detail=True, methods=['get', 'post'], url_path='carteira')
    def carteira(self, request, pk=None):
        """Carteira de clientes do vendedor (GET lista; POST vincula)."""
        vendedor = self.get_object()
        if request.method == 'GET':
            itens = (
                CarteiraCliente.objects.filter(vendedor=vendedor)
                .select_related('cliente')
                .order_by('-ativo', 'cliente__razao_social')
            )
            return Response(CarteiraClienteSerializer(itens, many=True).data)
        self._bloquear_escrita_externo()
        cliente_id = request.data.get('cliente')
        if not cliente_id:
            raise ValidationError({'cliente': 'Informe o cliente da carteira.'})
        try:
            item, criado = CarteiraCliente.objects.get_or_create(
                vendedor=vendedor,
                cliente_id=cliente_id,
                defaults={'observacoes': request.data.get('observacoes', '')},
            )
        except IntegrityError as exc:
            raise ValidationError({'cliente': 'Cliente inválido.'}) from exc
        if not criado and not item.ativo:
            item.ativo = True
            item.save(update_fields=['ativo', 'atualizado_em'])
        return Response(
            CarteiraClienteSerializer(item).data,
            status=status.HTTP_201_CREATED if criado else status.HTTP_200_OK,
        )

    @action(
        detail=True, methods=['delete'],
        url_path=r'carteira/(?P<carteira_id>[0-9]+)',
    )
    def carteira_remover(self, request, pk=None, carteira_id=None):
        """Desativa (não apaga) um cliente da carteira."""
        self._bloquear_escrita_externo()
        vendedor = self.get_object()
        item = CarteiraCliente.objects.filter(
            pk=carteira_id, vendedor=vendedor,
        ).first()
        if item is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        item.ativo = False
        item.save(update_fields=['ativo', 'atualizado_em'])
        return Response(CarteiraClienteSerializer(item).data)

    @action(detail=False, methods=['get'], url_path='comissoes')
    def comissoes(self, request):
        """Relatório de comissões sobre faturado com NF-e (período opcional)."""
        def _data(nome):
            bruto = (request.query_params.get(nome) or '').strip()
            if not bruto:
                return None
            try:
                return date.fromisoformat(bruto)
            except ValueError as exc:
                raise ValidationError({nome: 'Data inválida (use AAAA-MM-DD).'}) from exc

        externo = self._externo()
        vendedor_id = externo.pk if externo is not None else None
        if vendedor_id is None:
            bruto = (request.query_params.get('vendedor_id') or '').strip()
            if bruto:
                try:
                    vendedor_id = int(bruto)
                except ValueError as exc:
                    raise ValidationError({'vendedor_id': 'Vendedor inválido.'}) from exc
        return Response(relatorio_comissoes(
            inicio=_data('inicio'), fim=_data('fim'), vendedor_id=vendedor_id,
        ))

    # -- Comissões e metas (Onda 2, fila 2026-12-25) ------------------
    def _vendedor_vinculado(self):
        """Vendedor (interno ou externo) vinculado ao usuário, ou None."""
        user = getattr(self.request, 'user', None)
        if user is None or not getattr(user, 'is_authenticated', False):
            return None
        from apps.core.rbac import usuario_eh_admin_global

        if usuario_eh_admin_global(user):
            return None
        return (
            Vendedor.objects.filter(usuario=user, ativo=True)
            .order_by('pk')
            .first()
        )

    def _eh_gestor_comissoes(self):
        """Gestor/admin (ou legado sem vínculo) vê todos e escreve."""
        user = getattr(self.request, 'user', None)
        if user is None or not getattr(user, 'is_authenticated', False):
            return False
        from apps.core.rbac import (
            papel_do_usuario,
            usuario_eh_admin_global,
            usuario_restrito,
        )

        if usuario_eh_admin_global(user):
            return True
        if not usuario_restrito(user):
            # Legado sem vínculo: comportamento histórico (equipe interna),
            # exceto quando é o próprio vendedor vinculado.
            return self._vendedor_vinculado() is None
        return papel_do_usuario(user) in ('gestor', 'admin')

    def _empresa_ids_escopo(self):
        """Ids de empresa do contexto (None = todas as permitidas)."""
        from apps.core.empresa_escopo import (
            _grupo_id_do_contexto,
            _valor_contexto_bruto,
            ids_grupo_empresa,
        )
        from apps.core.rbac import empresas_permitidas_ids

        user = getattr(self.request, 'user', None)
        permitidas = empresas_permitidas_ids(user)
        bruto = _valor_contexto_bruto(self.request)
        if bruto and bruto.lower() not in (
            'todas', 'todos', 'consolidado', 'all', '*',
        ):
            grupo_id = _grupo_id_do_contexto(bruto)
            if grupo_id is not None:
                ids = ids_grupo_empresa(grupo_id)
            elif bruto.isdigit():
                ids = [int(bruto)]
            else:
                ids = None
            if ids is not None:
                if permitidas is not None:
                    ids = [i for i in ids if i in permitidas]
                return ids
        return permitidas

    def _competencia_param(self, fonte):
        from .comissoes_metas import competencia_de

        bruto = fonte.get('competencia') or ''
        try:
            return competencia_de(bruto)
        except (ValueError, TypeError) as exc:
            raise ValidationError(
                {'competencia': 'Competência inválida (use AAAA-MM).'},
            ) from exc

    def _bloquear_escrita_comissoes(self):
        if not self._eh_gestor_comissoes():
            raise PermissionDenied(
                'Só gestor/admin altera metas, faixas e fechamentos.',
            )

    @action(detail=False, methods=['get'], url_path='painel-comissoes')
    def painel_comissoes(self, request):
        """Ranking mensal com meta, faixa e comissão líquida."""
        from .comissoes_metas import painel_comissoes

        competencia = self._competencia_param(request.query_params)
        vinculado = self._vendedor_vinculado()
        vendedor_id = None
        if vinculado is not None and not self._eh_gestor_comissoes():
            vendedor_id = vinculado.pk
        elif (request.query_params.get('vendedor_id') or '').strip():
            try:
                vendedor_id = int(request.query_params['vendedor_id'])
            except ValueError as exc:
                raise ValidationError(
                    {'vendedor_id': 'Vendedor inválido.'},
                ) from exc
        tipo = (request.query_params.get('tipo') or 'INTERNO').strip().upper()
        if tipo not in (Vendedor.Tipo.INTERNO, Vendedor.Tipo.EXTERNO, 'TODOS'):
            raise ValidationError({'tipo': 'Tipo inválido.'})
        return Response(painel_comissoes(
            competencia=competencia,
            empresa_ids=self._empresa_ids_escopo(),
            vendedor_id=vendedor_id,
            tipo=None if tipo == 'TODOS' else tipo,
        ))

    @action(detail=False, methods=['get'], url_path='extrato-comissao')
    def extrato_comissao(self, request):
        """Extrato mensal de um vendedor (o dele, se vinculado)."""
        from .comissoes_metas import extrato_comissao

        competencia = self._competencia_param(request.query_params)
        vinculado = self._vendedor_vinculado()
        if vinculado is not None and not self._eh_gestor_comissoes():
            vendedor = vinculado
        else:
            bruto = (request.query_params.get('vendedor_id') or '').strip()
            if not bruto:
                raise ValidationError(
                    {'vendedor_id': 'Informe o vendedor do extrato.'},
                )
            vendedor = Vendedor.objects.filter(pk=bruto).first()
            if vendedor is None:
                return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(extrato_comissao(
            vendedor=vendedor,
            competencia=competencia,
            empresa_ids=self._empresa_ids_escopo(),
        ))

    @action(detail=False, methods=['get', 'post'], url_path='metas')
    def metas(self, request):
        """Metas mensais individuais e da equipe (POST = upsert)."""
        from decimal import Decimal, InvalidOperation

        from .models import MetaVendedor

        if request.method == 'GET':
            competencia = self._competencia_param(request.query_params)
            qs = MetaVendedor.objects.filter(
                competencia=competencia,
            ).select_related('vendedor', 'empresa')
            empresa_ids = self._empresa_ids_escopo()
            if empresa_ids is not None:
                qs = qs.filter(empresa_id__in=empresa_ids)
            vinculado = self._vendedor_vinculado()
            if vinculado is not None and not self._eh_gestor_comissoes():
                qs = qs.filter(
                    Q(vendedor=vinculado) | Q(vendedor__isnull=True),
                )
            return Response([
                {
                    'id': m.pk,
                    'vendedor_id': m.vendedor_id,
                    'vendedor_nome': m.vendedor.nome if m.vendedor_id else None,
                    'empresa_id': m.empresa_id,
                    'competencia': m.competencia.strftime('%Y-%m'),
                    'valor_meta': str(m.valor_meta),
                }
                for m in qs.order_by('empresa_id', 'vendedor__nome')
            ])

        self._bloquear_escrita_comissoes()
        competencia = self._competencia_param(request.data)
        empresa_id = request.data.get('empresa_id') or request.data.get('empresa')
        if not empresa_id:
            ativa = self.empresa_ativa_da_requisicao()
            empresa_id = ativa.pk if ativa else None
        if not empresa_id:
            raise ValidationError({'empresa_id': 'Informe a empresa da meta.'})
        empresa_ids = self._empresa_ids_escopo()
        if empresa_ids is not None and int(empresa_id) not in empresa_ids:
            raise PermissionDenied('Empresa fora do seu acesso.')
        try:
            valor = Decimal(str(request.data.get('valor_meta') or '0'))
        except InvalidOperation as exc:
            raise ValidationError({'valor_meta': 'Valor inválido.'}) from exc
        if valor < 0:
            raise ValidationError({'valor_meta': 'Meta não pode ser negativa.'})
        vendedor_id = request.data.get('vendedor_id') or None
        meta, criada = MetaVendedor.objects.update_or_create(
            vendedor_id=vendedor_id,
            empresa_id=int(empresa_id),
            competencia=competencia,
            defaults={
                'valor_meta': valor,
                'observacoes': request.data.get('observacoes', '') or '',
            },
        )
        return Response(
            {
                'id': meta.pk,
                'vendedor_id': meta.vendedor_id,
                'empresa_id': meta.empresa_id,
                'competencia': meta.competencia.strftime('%Y-%m'),
                'valor_meta': str(meta.valor_meta),
            },
            status=status.HTTP_201_CREATED if criada else status.HTTP_200_OK,
        )

    @action(detail=False, methods=['get', 'post'], url_path='faixas-comissao')
    def faixas_comissao(self, request):
        """Faixas de comissão por atingimento (POST cria)."""
        from decimal import Decimal, InvalidOperation

        from .models import FaixaComissaoVendedor

        if request.method == 'GET':
            qs = FaixaComissaoVendedor.objects.filter(
                ativo=True,
            ).select_related('vendedor', 'empresa')
            vinculado = self._vendedor_vinculado()
            if vinculado is not None and not self._eh_gestor_comissoes():
                qs = qs.filter(vendedor=vinculado)
            elif (request.query_params.get('vendedor_id') or '').strip():
                qs = qs.filter(
                    vendedor_id=request.query_params['vendedor_id'],
                )
            return Response([
                {
                    'id': f.pk,
                    'vendedor_id': f.vendedor_id,
                    'vendedor_nome': f.vendedor.nome,
                    'empresa_id': f.empresa_id,
                    'atingimento_minimo_percentual': str(
                        f.atingimento_minimo_percentual,
                    ),
                    'comissao_percentual': str(f.comissao_percentual),
                }
                for f in qs.order_by(
                    'vendedor__nome', 'atingimento_minimo_percentual',
                )
            ])

        self._bloquear_escrita_comissoes()
        vendedor_id = request.data.get('vendedor_id')
        if not vendedor_id:
            raise ValidationError({'vendedor_id': 'Informe o vendedor.'})
        try:
            atingimento = Decimal(str(
                request.data.get('atingimento_minimo_percentual') or '0',
            ))
            percentual = Decimal(str(
                request.data.get('comissao_percentual') or '0',
            ))
        except InvalidOperation as exc:
            raise ValidationError({'faixa': 'Percentual inválido.'}) from exc
        if atingimento < 0 or percentual < 0:
            raise ValidationError({'faixa': 'Percentual não pode ser negativo.'})
        faixa = FaixaComissaoVendedor.objects.create(
            vendedor_id=int(vendedor_id),
            empresa_id=request.data.get('empresa_id') or None,
            atingimento_minimo_percentual=atingimento,
            comissao_percentual=percentual,
        )
        return Response(
            {
                'id': faixa.pk,
                'vendedor_id': faixa.vendedor_id,
                'empresa_id': faixa.empresa_id,
                'atingimento_minimo_percentual': str(
                    faixa.atingimento_minimo_percentual,
                ),
                'comissao_percentual': str(faixa.comissao_percentual),
            },
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=False, methods=['delete'],
        url_path=r'faixas-comissao/(?P<faixa_id>[0-9]+)',
    )
    def faixa_comissao_remover(self, request, faixa_id=None):
        """Desativa (não apaga) uma faixa de comissão."""
        from .models import FaixaComissaoVendedor

        self._bloquear_escrita_comissoes()
        faixa = FaixaComissaoVendedor.objects.filter(pk=faixa_id).first()
        if faixa is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        faixa.ativo = False
        faixa.save(update_fields=['ativo', 'atualizado_em'])
        return Response({'id': faixa.pk, 'ativo': False})

    @action(detail=False, methods=['post'], url_path='ajuste-comissao')
    def ajuste_comissao(self, request):
        """Registra estorno de devolução ou ajuste manual assinado."""
        from decimal import Decimal, InvalidOperation

        from .models import AjusteComissaoVendedor

        self._bloquear_escrita_comissoes()
        competencia = self._competencia_param(request.data)
        vendedor_id = request.data.get('vendedor_id')
        empresa_id = request.data.get('empresa_id') or request.data.get('empresa')
        if not vendedor_id:
            raise ValidationError({'vendedor_id': 'Informe o vendedor.'})
        if not empresa_id:
            ativa = self.empresa_ativa_da_requisicao()
            empresa_id = ativa.pk if ativa else None
        if not empresa_id:
            raise ValidationError({'empresa_id': 'Informe a empresa.'})
        tipo = (request.data.get('tipo') or 'AJUSTE_MANUAL').strip().upper()
        if tipo not in AjusteComissaoVendedor.Tipo.values:
            raise ValidationError({'tipo': 'Tipo de ajuste inválido.'})
        try:
            valor = Decimal(str(request.data.get('valor') or '0'))
            base_ref = Decimal(str(request.data.get('base_referencia') or '0'))
        except InvalidOperation as exc:
            raise ValidationError({'valor': 'Valor inválido.'}) from exc
        if valor == 0:
            raise ValidationError({'valor': 'Informe o valor do ajuste.'})
        ajuste = AjusteComissaoVendedor.objects.create(
            vendedor_id=int(vendedor_id),
            empresa_id=int(empresa_id),
            competencia=competencia,
            tipo=tipo,
            valor=valor,
            base_referencia=base_ref,
            faturamento_id=request.data.get('faturamento_id') or None,
            descricao=request.data.get('descricao', '') or '',
            criado_por=request.user,
        )
        return Response(
            {
                'id': ajuste.pk,
                'vendedor_id': ajuste.vendedor_id,
                'empresa_id': ajuste.empresa_id,
                'competencia': ajuste.competencia.strftime('%Y-%m'),
                'tipo': ajuste.tipo,
                'valor': str(ajuste.valor),
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=['post'], url_path='fechar-comissao')
    def fechar_comissao(self, request):
        """Fecha a competência do vendedor e gera título a pagar."""
        from .comissoes_metas import fechar_comissao as _fechar

        self._bloquear_escrita_comissoes()
        competencia = self._competencia_param(request.data)
        vendedor_id = request.data.get('vendedor_id')
        empresa_id = request.data.get('empresa_id') or request.data.get('empresa')
        if not vendedor_id:
            raise ValidationError({'vendedor_id': 'Informe o vendedor.'})
        if not empresa_id:
            ativa = self.empresa_ativa_da_requisicao()
            empresa_id = ativa.pk if ativa else None
        if not empresa_id:
            raise ValidationError({'empresa_id': 'Informe a empresa.'})
        empresa_ids = self._empresa_ids_escopo()
        if empresa_ids is not None and int(empresa_id) not in empresa_ids:
            raise PermissionDenied('Empresa fora do seu acesso.')
        vendedor = Vendedor.objects.filter(pk=vendedor_id).first()
        if vendedor is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        from apps.cadastros.models import Empresa

        empresa = Empresa.objects.filter(pk=empresa_id).first()
        if empresa is None:
            return Response(status=status.HTTP_404_NOT_FOUND)
        vencimento = None
        bruto_venc = (request.data.get('vencimento') or '').strip()
        if bruto_venc:
            try:
                vencimento = date.fromisoformat(bruto_venc)
            except ValueError as exc:
                raise ValidationError(
                    {'vencimento': 'Data inválida (use AAAA-MM-DD).'},
                ) from exc
        fechamento, criado = _fechar(
            vendedor=vendedor, empresa=empresa, competencia=competencia,
            usuario=request.user, vencimento=vencimento,
            observacoes=request.data.get('observacoes', '') or '',
        )
        return Response(
            {
                'id': fechamento.pk,
                'vendedor_id': fechamento.vendedor_id,
                'empresa_id': fechamento.empresa_id,
                'competencia': fechamento.competencia.strftime('%Y-%m'),
                'base_faturada': str(fechamento.base_faturada),
                'meta_valor': (
                    str(fechamento.meta_valor)
                    if fechamento.meta_valor is not None else None
                ),
                'atingimento_percentual': (
                    str(fechamento.atingimento_percentual)
                    if fechamento.atingimento_percentual is not None else None
                ),
                'comissao_percentual_aplicado': str(
                    fechamento.comissao_percentual_aplicado,
                ),
                'comissao_bruta': str(fechamento.comissao_bruta),
                'total_estornos': str(fechamento.total_estornos),
                'comissao_liquida': str(fechamento.comissao_liquida),
                'status': fechamento.status,
                'titulo_financeiro_id': fechamento.titulo_financeiro_id,
            },
            status=status.HTTP_201_CREATED if criado else status.HTTP_200_OK,
        )
