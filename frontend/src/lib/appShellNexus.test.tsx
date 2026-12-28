import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

import { Header } from '@/components/Header';
import { PageHeader } from '@/components/PageHeader';
import { MainLayout } from '@/components/MainLayout';
import { TopBar } from '@/components/layout/TopBar';
import { NAVIGATION_MODULES, getNavigationModule, resolveNavigation } from '@/config/navigation';
import { ModuleTabs } from '@/components/pattern/ModuleTabs';
import { AppsHome } from '@/pages/Apps/AppsHome';
import { BIPageLayout } from '@/components/bi/BIPageLayout';
import { BIAccessDenied } from '@/components/bi/BIAccessDenied';
import { BIModuleCard } from '@/components/bi/BIModuleCard';
import { BIModuleNav } from '@/components/bi/BIModuleNav';
import { BIFilterBar } from '@/components/bi/BIFilterBar';
import { kpiTom } from '@/components/bi/dashboardBiConfig';
import type { BIKpi, DashboardModuloHome, DashboardPermissoes } from '@/services/api/dashboard';

vi.mock('@/hooks/useAppContexto', () => ({
  useAppContexto: () => ({
    contexto: {
      empresa: { id: 1, nome_exibicao: 'NEXUS VÁLVULAS', cnpj: '12345678000199', ambiente: 'homologacao' },
      usuario: { id: 1, nome: 'Admin', nome_exibicao: 'Admin', email: 'a@t.com', perfil_label: 'Administrador', is_admin: true },
      colaborador: null,
      ambiente: 'homologacao',
      ambiente_label: 'Homologação',
    },
    loading: false,
  }),
  clearAppContextoCache: vi.fn(),
}));

vi.mock('@/components/layout/NotificacoesSino', () => ({
  NotificacoesSino: () => <a href="/notificacoes" aria-label="Notificações" />,
}));

const css = readFileSync(resolve(process.cwd(), 'src/index.css'), 'utf8');
const tailwind = readFileSync(resolve(process.cwd(), 'tailwind.config.ts'), 'utf8');

describe('App shell 3.8 — identidade visual Nexus', () => {
  it('index.css declara o azul e o laranja Nexus como tokens', () => {
    // Protótipo aprovado: petrol #1F3552 e laranja #F57C00
    expect(css).toMatch(/--nexus-blue:\s*214 45% 22%/);
    expect(css).toMatch(/--nexus-orange:\s*30 100% 48%/);
    expect(tailwind).toMatch(/nexus:/);
    expect(tailwind).toMatch(/"hsl\(var\(--nexus-orange\)\)"/);
  });

  it('aba ativa do módulo usa marcador laranja e tokens semânticos existem', () => {
    const fiscal = getNavigationModule('fiscal');
    render(
      <MemoryRouter initialEntries={['/nfe-saida']}>
        {fiscal ? <ModuleTabs module={fiscal} activeTabId={resolveNavigation('/nfe-saida').tab?.id} /> : null}
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: 'Saída' }).className).toMatch(/border-nexus-orange/);
    expect(css).toMatch(/--success-soft:/);
    expect(css).toMatch(/--warning-soft:/);
    expect(css).toMatch(/--destructive-soft:/);
    expect(css).toMatch(/--control-height:/);
  });

  it('a TopBar é petrol como o protótipo', () => {
    render(
      <MemoryRouter initialEntries={['/produtos']}>
        <TopBar />
      </MemoryRouter>,
    );
    expect(document.querySelector('header')?.className).toMatch(/bg-nexus-petrol/);
  });

  it('botão de busca é o laranja da marca e não há "+ Novo" na barra', () => {
    render(
      <MemoryRouter initialEntries={['/produtos']}>
        <TopBar />
      </MemoryRouter>,
    );
    expect(screen.queryByRole('link', { name: 'Criar novo registro' })).not.toBeInTheDocument();
    const buscar = screen.getByRole('button', { name: 'Buscar' });
    expect(buscar.className).toMatch(/bg-nexus-orange/);
    expect(buscar.className).toMatch(/hover:bg-nexus-orange-strong/);
    expect(buscar.className).not.toMatch(/bg-primary/);
  });

  it('a busca fica entre a marca e as notificações, como no protótipo', () => {
    render(
      <MemoryRouter initialEntries={['/produtos']}>
        <TopBar />
      </MemoryRouter>,
    );
    const header = document.querySelector('header')!;
    const kids = Array.from(header.children);
    const searchBox = screen.getByLabelText('Buscar tela, cliente, documento').closest('form')!;
    const marca = screen.getByRole('link', { name: /ir para a tela inicial/i });
    const sino = screen.getByRole('link', { name: 'Notificações' });

    expect(searchBox.className).toMatch(/flex-1/);
    expect(kids.indexOf(marca) + 1).toBe(kids.indexOf(searchBox));
    expect(kids.indexOf(searchBox) + 1).toBe(kids.indexOf(sino));
  });
});

describe('Shell único — busca em página dedicada', () => {
  it('TopBar envia para /busca e não renderiza painel de resultados', () => {
    const topBar = readFileSync(resolve(process.cwd(), 'src/components/layout/TopBar.tsx'), 'utf8');
    const busca = readFileSync(resolve(process.cwd(), 'src/pages/BuscaPage.tsx'), 'utf8');
    expect(topBar).toMatch(/\/busca\?q=/);
    expect(topBar).not.toMatch(/aria-haspopup|role="menu"|createPortal/);
    expect(busca).toMatch(/buscaGlobal/);
    expect(busca).toMatch(/searchNavigationFunctions/);
  });
});

describe('Shell único — breadcrumb e abas sem submenu lateral', () => {
  it('breadcrumb fica visível e não existe botão de menu', () => {
    render(
      <MemoryRouter initialEntries={['/produtos']}>
        <Header breadcrumbs={resolveNavigation('/produtos').breadcrumbs} />
      </MemoryRouter>,
    );
    const breadcrumb = screen.getByRole('navigation', { name: 'Breadcrumb' });
    expect(breadcrumb.className).not.toMatch(/hidden/);
    expect(breadcrumb).toHaveTextContent('Início');
    expect(breadcrumb).toHaveTextContent('Catálogo');
    expect(breadcrumb).toHaveTextContent('Produtos');
    expect(screen.queryByRole('button', { name: 'Abrir menu' })).not.toBeInTheDocument();
  });

  it('módulo mostra abas horizontais e hub agrupado, sem aside lateral', () => {
    render(
      <MemoryRouter initialEntries={['/central-dfe']}>
        <Routes>
          <Route element={<MainLayout />}>
            <Route path="/central-dfe" element={<PageHeader title="Notas recebidas" />} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    expect(document.querySelector('aside')).toBeNull();
    expect(screen.getByRole('navigation', { name: 'Funções de Fiscal' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Visão geral' })).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('link', { name: /ir para a tela inicial/i })).toHaveAttribute('href', '/apps');
  });
});

describe('App shell 3.8 — abas BI no estilo Odoo', () => {
  const permissoes: DashboardPermissoes = {
    pode_ver_comercial: true,
    pode_ver_fiscal: true,
    pode_ver_estoque: true,
    pode_ver_expedicao: true,
    pode_ver_compras: true,
    pode_ver_qualidade: true,
    pode_ver_financeiro: true,
    pode_ver_consolidado: true,
  };

  it('a aba ativa é sublinhada em azul Nexus; nenhuma pílula colorida sobra', () => {
    render(
      <MemoryRouter initialEntries={['/dashboard/comercial']}>
        <BIModuleNav permissoes={permissoes} />
      </MemoryRouter>,
    );
    const ativa = screen.getByRole('link', { name: 'Comercial' });
    expect(ativa.className).toMatch(/border-b-2/);
    expect(ativa.className).toMatch(/border-nexus-blue/);
    expect(ativa.className).toMatch(/text-nexus-blue/);
    expect(ativa.className).not.toMatch(/rounded-full/);
    expect(ativa.className).not.toMatch(/bg-primary/);
    expect(ativa).toHaveAttribute('aria-current', 'page');

    const inativa = screen.getByRole('link', { name: 'Visão geral' });
    expect(inativa.className).toMatch(/border-transparent/);
    expect(inativa.className).toMatch(/text-muted-foreground/);
    expect(inativa).not.toHaveAttribute('aria-current');
  });
});

describe('App shell 3.8 — área de conteúdo', () => {
  it('--surface-muted é o cinza claro pedido (210 40% 98% = slate-50) e o main o usa', () => {
    expect(css).toMatch(/--surface-muted:\s*210 29% 97%/);
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route element={<MainLayout />}>
            <Route path="/dashboard" element={<div>Painel</div>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    expect(document.querySelector('main')?.className).toMatch(/bg-surface-muted/);
    expect(document.querySelector('aside')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Abrir menu' })).not.toBeInTheDocument();
    expect(screen.getByText('Painel')).toBeInTheDocument();
  });

  it('em módulo sem abas no protótipo o main continua cinza e não há abas', () => {
    render(
      <MemoryRouter initialEntries={['/produtos']}>
        <Routes>
          <Route element={<MainLayout />}>
            <Route path="/produtos" element={<div>Lista</div>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    expect(document.querySelector('main')?.className).toMatch(/bg-surface-muted/);
    expect(document.querySelector('aside')).toBeNull();
    expect(screen.queryByRole('navigation', { name: 'Funções de Catálogo' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Abrir menu' })).not.toBeInTheDocument();
  });
});

describe('App shell 3.8 — título duplicado virou h1 acessível', () => {
  it('titleVisible={false} mantém o h1, só que fora da tela', () => {
    render(
      <MemoryRouter>
        <BIPageLayout title="Dashboard" titleVisible={false} subtitle="Visão executiva dos módulos permitidos ao seu perfil">
          <div>KPIs</div>
        </BIPageLayout>
      </MemoryRouter>,
    );
    const h1 = document.querySelector('h1');
    expect(h1?.textContent).toBe('Dashboard');
    expect(h1?.className).toBe('sr-only');
    expect(screen.getByText('Visão executiva dos módulos permitidos ao seu perfil')).toBeInTheDocument();
  });

  it('com titleVisible omitido o h1 visível continua igual (demais páginas BI não mudam)', () => {
    render(
      <MemoryRouter>
        <BIPageLayout title="BI Comercial">x</BIPageLayout>
      </MemoryRouter>,
    );
    expect(document.querySelector('h1')?.className).toBe('nexus-heading-xl');
  });

  it('Painel de indicadores e os 7 painéis BI pedem o título invisível', () => {
    const home = readFileSync(resolve(process.cwd(), 'src/pages/dashboard/DashboardHome.tsx'), 'utf8');
    const modulo = readFileSync(resolve(process.cwd(), 'src/pages/dashboard/DashboardModuloView.tsx'), 'utf8');
    expect(home).toMatch(/title="Painel de indicadores"\s*\n\s*titleVisible=\{false\}/);
    // um call site no ramo de erro + um no ramo normal = as 8 rotas /dashboard*
    expect(modulo.match(/titleVisible=\{false\}/g)).toHaveLength(2);
    expect(modulo).toMatch(/title=\{`BI \$\{MODULO_LABELS\[modulo\]\}`\}\s*\n\s*titleVisible=\{false\}/);
  });

  it('até o estado de acesso negado tem h1 acessível', () => {
    render(
      <MemoryRouter>
        <BIAccessDenied modulo="Fiscal" />
      </MemoryRouter>,
    );
    expect(document.querySelector('h1')?.textContent).toBe('Painel Fiscal');
    expect(document.querySelector('h1')?.className).toBe('sr-only');
    expect(screen.getByRole('heading', { level: 2, name: 'Acesso restrito' })).toBeInTheDocument();
  });
});

const backendBi = readFileSync(
  resolve(process.cwd(), '../backend/nexus_erp/dashboard_bi_service.py'),
  'utf8',
);

function kpi(id: string, titulo: string, valor: string | number, formato = 'numero'): BIKpi {
  return { id, titulo, valor, formato };
}

function card(modulo: string, kpis: BIKpi[], heroKpiId: string): DashboardModuloHome {
  return {
    modulo,
    titulo: modulo.charAt(0).toUpperCase() + modulo.slice(1),
    kpis,
    alerta_principal: null,
    link_bi: modulo === 'fiscal' ? '/fiscal/painel' : `/dashboard/${modulo}`,
    hero_kpi_id: heroKpiId,
  };
}

describe('Dashboard 3.8 — CAMADA 1: card de KPI denso', () => {
  // `modulo` é o código (chave de MODULO_ICONE/MODULO_HERO_KPI); `titulo` é a label.
  const fiscal = card('fiscal', [
    kpi('nfe_auth_prod', 'Autorizadas produção', 78),
    kpi('nfe_rej_prod', 'Rejeitadas produção', 0),
    kpi('nfe_enviada_prod', 'Enviadas produção', 4),
  ], 'nfe_auth_prod');

  it('padding p-4, título text-sm e número do hero text-2xl (não 3xl)', () => {
    render(
      <MemoryRouter>
        <BIModuleCard modulo={fiscal} />
      </MemoryRouter>,
    );
    const raiz = document.querySelector('.erp-card');
    expect(raiz?.className).toMatch(/\bp-4\b/);
    expect(raiz?.className).not.toMatch(/\bp-6\b/);
    const h2 = screen.getByRole('heading', { level: 2, name: 'Fiscal' });
    expect(h2.className).toMatch(/text-sm/);
    expect(h2.className).toMatch(/font-semibold/);
    expect(h2.className).not.toMatch(/text-lg/);
    const heroi = screen.getByText('78');
    expect(heroi.className).toMatch(/text-2xl/);
    expect(heroi.className).not.toMatch(/text-3xl/);
  });

  it('título do card tem ícone Lucide 16px na cor do módulo', () => {
    render(
      <MemoryRouter>
        <BIModuleCard modulo={fiscal} />
      </MemoryRouter>,
    );
    const icone = document.querySelector('h2')?.parentElement?.querySelector('svg');
    expect(icone).not.toBeNull();
    expect(icone?.getAttribute('class')).toMatch(/h-4 w-4/);
    expect(icone?.getAttribute('class')).toMatch(/text-nexus-blue/);
  });

  it('badge do KPI secundário segue a tonalidade: warning para alerta, muted para zero', () => {
    render(
      <MemoryRouter>
        <BIModuleCard modulo={fiscal} />
      </MemoryRouter>,
    );
    expect(screen.getByText('0').className).toMatch(/bg-muted/);
    expect(screen.getByText('4').className).toMatch(/bg-warning-soft/);
    expect(screen.getByText('0').className).not.toMatch(/bg-destructive-soft/);
  });

  it('rodapé é link "Ver painel" discreto, não botão', () => {
    render(
      <MemoryRouter>
        <BIModuleCard modulo={fiscal} />
      </MemoryRouter>,
    );
    const link = screen.getByRole('link', { name: /Ver painel/ });
    expect(link.getAttribute('href')).toBe('/fiscal/painel');
    expect(link.className).toMatch(/text-xs/);
    expect(link.className).toMatch(/text-nexus-blue/);
    expect(link.className).toMatch(/hover:underline/);
    expect(link.className).not.toMatch(/bg-primary/);
  });

  it('números positivos do hero ficam em verde', () => {
    render(
      <MemoryRouter>
        <BIModuleCard modulo={card('comercial', [kpi('pedidos_faturados', 'Faturados', 12)], 'pedidos_faturados')} />
      </MemoryRouter>,
    );
    expect(screen.getByText('12').className).toMatch(/text-success/);
  });

  it('kpiTom: zero neutraliza o alerta e id desconhecido fica neutro', () => {
    expect(kpiTom(kpi('nfe_rej_prod', 'Rejeitadas', 0))).toBe('neutro');
    expect(kpiTom(kpi('nfe_rej_prod', 'Rejeitadas', 3))).toBe('erro');
    expect(kpiTom(kpi('pedidos_abertos', 'Pedidos abertos', 0))).toBe('neutro');
    expect(kpiTom(kpi('pedidos_abertos', 'Pedidos abertos', 1))).toBe('alerta');
    expect(kpiTom(kpi('algum_kpi_novo', 'Novo', 5))).toBe('neutro');
    expect(kpiTom({ id: 'valor_aberto', titulo: 'Valor a faturar', valor: '0.00', formato: 'moeda' })).toBe('neutro');
  });

  it('todo KPI mapeado em dashboardBiConfig existe no serviço BI do backend', () => {
    const config = readFileSync(
      resolve(process.cwd(), 'src/components/bi/dashboardBiConfig.ts'),
      'utf8',
    );
    const blocos = [
      /const KPI_POSITIVOS = new Set\(\[(.*?)\]\);/s,
      /const KPI_ALERTAS = new Set\(\[(.*?)\]\);/s,
      /const KPI_ERROS = new Set\(\[(.*?)\]\);/s,
    ];
    const ids = blocos
      .map((re) => config.match(re)?.[1] ?? '')
      .flatMap((corpo) => corpo.match(/'[a-z0-9_]+'/g) ?? [])
      .map((s) => s.replace(/'/g, ''));
    expect(ids.length).toBeGreaterThan(20);
    for (const id of ids) {
      expect(backendBi, `id '${id}' não é produzido por _kpi(...)`).toContain(`'${id}'`);
    }
  });
});

describe('Dashboard 3.8 — CAMADA 2: toolbar de filtros', () => {
  it('some o card: uma linha transparente alinhada à direita', () => {
    render(
      <BIFilterBar
        filters={{ periodo: 'mes_atual', empresa_id: '', status: '' }}
        onApply={vi.fn()}
        onClear={vi.fn()}
        showEmpresa={false}
      />,
    );
    // Item 9 Onda 2: período só nos chips (sem select duplicado); a linha
    // de chips segue transparente e alinhada à direita.
    const raiz = screen.getByRole('group', { name: 'Período' });
    expect(raiz.className).not.toMatch(/erp-card/);
    expect(raiz.className).toMatch(/justify-end/);
    expect(document.querySelector('svg')?.getAttribute('class')).toMatch(/h-3\.5/);
  });

  it('Aplicar azul Nexus (período personalizado) e Limpar muted', () => {
    render(
      <BIFilterBar
        filters={{ periodo: 'personalizado', empresa_id: '', status: '' }}
        onApply={vi.fn()}
        onClear={vi.fn()}
        showEmpresa={false}
      />,
    );
    const aplicar = screen.getByRole('button', { name: 'Aplicar' });
    expect(aplicar.className).toMatch(/bg-nexus-blue/);
    expect(aplicar.className).toMatch(/text-white/);
    expect(aplicar.className).toMatch(/h-9/);
    const limpar = screen.getByRole('button', { name: 'Limpar' });
    expect(limpar.className).toMatch(/text-muted-foreground/);
    expect(limpar.className).toMatch(/hover:text-foreground/);
    expect(limpar.className).not.toMatch(/erp-btn-outline/);
  });

  it('período tem nome acessível único, sem select duplicando os chips', () => {
    render(
      <BIFilterBar
        filters={{ periodo: 'mes_atual', empresa_id: '', status: '' }}
        onApply={vi.fn()}
        onClear={vi.fn()}
        showEmpresa={false}
      />,
    );
    expect(screen.getByRole('group', { name: 'Período' })).toBeInTheDocument();
    expect(screen.queryByLabelText('Período', { selector: 'select' })).not.toBeInTheDocument();
  });
});

describe('Dashboard 3.8 — CAMADA 3: abas com ícone e header compacto', () => {
  const permissoes: DashboardPermissoes = {
    pode_ver_comercial: true,
    pode_ver_fiscal: true,
    pode_ver_estoque: true,
    pode_ver_expedicao: true,
    pode_ver_compras: true,
    pode_ver_qualidade: true,
    pode_ver_financeiro: true,
    pode_ver_consolidado: true,
  };

  it('cada aba tem ícone 16px antes do texto', () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <BIModuleNav permissoes={permissoes} />
      </MemoryRouter>,
    );
    for (const label of ['Visão geral', 'Comercial', 'Fiscal']) {
      const aba = screen.getByRole('link', { name: label });
      expect(aba.className).toMatch(/gap-1\.5/);
      expect(aba.querySelectorAll('svg')).toHaveLength(1);
      expect(aba.querySelector('svg')?.getAttribute('class')).toMatch(/h-4 w-4/);
    }
  });

  it('breadcrumb do protótipo: 13.5px, separador › e dentro da página', () => {
    render(
      <MemoryRouter initialEntries={['/produtos']}>
        <Header breadcrumbs={resolveNavigation('/produtos').breadcrumbs} />
      </MemoryRouter>,
    );
    const breadcrumb = screen.getByRole('navigation', { name: 'Breadcrumb' });
    expect(breadcrumb.className).toMatch(/nexus-crumbs/);
    expect(breadcrumb).toHaveTextContent('›');
  });

  it('selos saem do Header só quando a página os assume', () => {
    const { unmount } = render(
      <MemoryRouter>
        <Header breadcrumbs={[{ label: 'Início' }]} />
      </MemoryRouter>,
    );
    expect(screen.getByText('NEXUS VÁLVULAS')).toBeInTheDocument();
    expect(screen.getByText('Homologação')).toBeInTheDocument();
    unmount();

    render(
      <MemoryRouter>
        <Header breadcrumbs={[{ label: 'Início' }]} mostraSelos={false} />
      </MemoryRouter>,
    );
    expect(screen.queryByText('NEXUS VÁLVULAS')).not.toBeInTheDocument();
    expect(screen.queryByText('Homologação')).not.toBeInTheDocument();
  });

  it('no Dashboard o selo vive no topo do conteúdo BI', () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route element={<MainLayout />}>
            <Route path="/dashboard" element={<BIPageLayout title="Dashboard">KPIs</BIPageLayout>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByText('NEXUS VÁLVULAS')).toBeInTheDocument();
    expect(screen.getByText('Homologação')).toBeInTheDocument();
    expect(document.querySelector('h1')?.className).toBe('nexus-heading-xl');
  });

  it('em rota de módulo o Header ainda mostra o selo (94 rotas sem BI)', () => {
    render(
      <MemoryRouter initialEntries={['/nfe-saida']}>
        <Routes>
          <Route element={<MainLayout />}>
            <Route path="/nfe-saida" element={<div>Lista</div>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.getByText('NEXUS VÁLVULAS')).toBeInTheDocument();
  });
});

describe('Dashboard 3.8 — CAMADA 4: espaçamento', () => {
  it('grade de cards do Dashboard usa gap-4', () => {
    const home = readFileSync(resolve(process.cwd(), 'src/pages/dashboard/DashboardHome.tsx'), 'utf8');
    expect(home).toMatch(/grid grid-cols-1 md:grid-cols-2 2xl:grid-cols-3 gap-4/);
    expect(home).not.toMatch(/gap-5 mb-8/);
  });

  it('BIPageLayout troca a seção de 1.5rem por space-y-4', () => {
    const layout = readFileSync(resolve(process.cwd(), 'src/components/bi/BIPageLayout.tsx'), 'utf8');
    expect(layout).toMatch(/className="space-y-4"/);
    expect(layout).not.toMatch(/space-y-\[var\(--section-gap\)\]/);
  });

  it('o sparkline de 7 dias não é desenhado sem série no payload', () => {
    const cardSrc = readFileSync(resolve(process.cwd(), 'src/components/bi/BIModuleCard.tsx'), 'utf8');
    expect(cardSrc).not.toMatch(/recharts|Sparkline|ResponsiveContainer/);
    expect(backendBi).not.toMatch(/'serie|'historico_dias|ultimos_7_dias_dados/);
  });
});

describe('App shell 3.8 — tela de Aplicativos é a primeira após o login', () => {
  const appSrc = readFileSync(resolve(process.cwd(), 'src/App.tsx'), 'utf8');
  const loginSrc = readFileSync(resolve(process.cwd(), 'src/pages/Login.tsx'), 'utf8');

  it('a raiz redireciona para /apps e a rota existe com AppsHome', () => {
    expect(appSrc).toMatch(/<Route index element=\{<Navigate to="\/apps" replace \/>\} \/>/);
    expect(appSrc).toMatch(/<Route path="apps" element=\{<AppsHome \/>\} \/>/);
    expect(appSrc).not.toMatch(/<Navigate to="\/dashboard" replace \/>/);
  });

  it('o login manda para /apps, não para o Dashboard', () => {
    expect(loginSrc).toMatch(/navigate\('\/apps'\)/);
    expect(loginSrc).not.toMatch(/navigate\('\/dashboard'\)/);
  });

  it('o logo Nexus Válvulas leva para /apps', () => {
    render(
      <MemoryRouter initialEntries={['/produtos']}>
        <TopBar />
      </MemoryRouter>,
    );
    expect(screen.getByText('Nexus Válvulas').closest('a')).toHaveAttribute('href', '/apps');
  });

  it('em /apps não há submenu lateral: ficam TopBar, breadcrumb e grade de módulos', () => {
    render(
      <MemoryRouter initialEntries={['/apps']}>
        <Routes>
          <Route element={<MainLayout />}>
            <Route path="/apps" element={<AppsHome />} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    expect(document.querySelector('aside')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Abrir menu' })).not.toBeInTheDocument();
    // A saudação é o título da página; a palavra "Aplicativos" fica só no breadcrumb.
    expect(screen.getByRole('heading', { level: 1, name: 'Olá, Admin' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { level: 1, name: 'Aplicativos' })).toBeNull();
  });

  it('a home do protótipo não tem breadcrumb', () => {
    render(
      <MemoryRouter initialEntries={['/apps']}>
        <Routes>
          <Route element={<MainLayout />}>
            <Route path="/apps" element={<div>Grid</div>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    );
    expect(screen.queryByRole('navigation', { name: 'Breadcrumb' })).not.toBeInTheDocument();
    expect(screen.queryByText('Página')).toBeNull();
  });

  it('o grid usa os módulos do contrato de navegação, ligando ao hub', () => {
    window.localStorage.clear();
    render(
      <MemoryRouter initialEntries={['/apps']}>
        <AppsHome />
      </MemoryRouter>,
    );
    const main = document.querySelector('main') ?? document.body;
    const hrefs = within(main).getAllByRole('link').map((card) => card.getAttribute('href'));
    // Favoritos padrão do protótipo primeiro, depois a grade de módulos.
    expect(hrefs.slice(0, 4)).toEqual([
      '/financeiro/conciliacao',
      '/financeiro/contas-receber',
      '/propostas',
      '/nfe-saida',
    ]);
    NAVIGATION_MODULES.forEach((module) => {
      expect(hrefs).toContain(module.homePath);
    });
  });

  it('todos os módulos entram na mesma grade, sem seção Outros', () => {
    window.localStorage.clear();
    render(
      <MemoryRouter initialEntries={['/apps']}>
        <AppsHome />
      </MemoryRouter>,
    );
    expect(screen.queryByRole('heading', { name: 'Outros' })).not.toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Módulos' })).toBeInTheDocument();
    const hrefs = screen.getAllByRole('link').map((link) => link.getAttribute('href'));
    NAVIGATION_MODULES.forEach((module) => {
      expect(hrefs).toContain(module.homePath);
    });
  });

  it('card de módulo usa padding e ícone dos tokens do padrão', () => {
    const tela = readFileSync(resolve(process.cwd(), 'src/pages/Apps/AppsHome.tsx'), 'utf8');
    expect(tela).toMatch(/p-\[18px\]/);
    expect(tela).toMatch(/h-12 w-12/);
    expect(tela).toMatch(/Favoritos/);
    expect(tela).toMatch(/Favoritos e recentes/);
  });
});
