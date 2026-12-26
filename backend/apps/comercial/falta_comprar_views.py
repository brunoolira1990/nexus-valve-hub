"""Endpoint da visão "o que falta comprar" (multiempresa/RBAC de compras)."""

from rest_framework import viewsets
from rest_framework.response import Response

from apps.core.empresa_escopo import EmpresaEscopoMixin

from .falta_comprar import montar_falta_comprar


class FaltaComprarViewSet(EmpresaEscopoMixin, viewsets.ViewSet):
    rbac_modulo = 'compras'
    empresa_campo = 'empresa'

    def _empresa_ids_escopo(self):
        from apps.core.empresa_escopo import (
            _grupo_id_do_contexto,
            _valor_contexto_bruto,
            ids_grupo_empresa,
        )
        from apps.core.rbac import empresas_permitidas_ids

        permitidas = empresas_permitidas_ids(getattr(self.request, 'user', None))
        bruto = _valor_contexto_bruto(self.request)
        if bruto and bruto.lower() not in ('todas', 'todos', 'consolidado', 'all', '*'):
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

    def list(self, request):
        return Response(
            montar_falta_comprar(
                empresa_ids=self._empresa_ids_escopo(),
                busca=(request.query_params.get('search') or '').strip(),
            )
        )
