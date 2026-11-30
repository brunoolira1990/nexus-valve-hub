from apps.produtos.models import Produto
for cod in ['0020.04.01','0020.04.02','0020.04.03','0020.04.04']:
    p = Produto.objects.get(codigo_completo=cod)
    fam = p.familia
    td = getattr(fam, 'tipo_dimensional', '') if fam else ''
    is_manometro = 'MANOMETRO' in str(td)
    print(f'{cod}: familia={fam.codigo_figura if fam else None} tipo_dim={td} manometro={is_manometro}')
    print(f'   descricao ({len(p.descricao)} chars): {p.descricao[:80]}...')
