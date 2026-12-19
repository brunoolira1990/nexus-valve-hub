import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import type { NavigationFunction, NavigationModule } from '@/config/navigation';
import { PageHeader } from '@/components/PageHeader';

export interface ModuleHubShellProps {
  module: NavigationModule;
  favoriteIds?: Set<string>;
  onToggleFavorite?: (item: NavigationFunction) => void;
  children?: ReactNode;
}

/**
 * Hub do módulo no protótipo: Voltar, título, abas (Fiscal/Financeiro),
 * funções agrupadas por área em cartões com ícone e cor próprios de cada
 * função e "Abrir →". Voltar, faixa azul e contagem de funções são do
 * protótipo do Fiscal; nos demais hubs não há faixa nem contagem.
 */
export function ModuleHubShell({ module, children }: ModuleHubShellProps) {
  const groups = module.functions
    .filter((item) => item.showInHub !== false)
    .reduce<Array<{ label: string; items: NavigationFunction[] }>>((acc, item) => {
      const group = acc.find((candidate) => candidate.label === item.group);
      if (group) group.items.push(item);
      else acc.push({ label: item.group, items: [item] });
      return acc;
    }, []);

  return (
    <div>
      <Link to="/apps" className="nexus-back-btn">
        <ArrowLeft className="h-4 w-4" aria-hidden />
        Voltar para o início
      </Link>
      <PageHeader title={module.label} description={module.description} />
      {module.id === 'fiscal' ? (
        <div className="nexus-path-note">
          <b>Como os “subs” funcionam aqui:</b> em vez de abrir submenus na lateral, cada página
          mostra as próximas opções em cartões e botões. O caminho fica escrito no topo — por
          exemplo <b>Início › Fiscal › NF-e de saída › NF-e</b> — e o Voltar está sempre ali.
        </div>
      ) : null}
      {children}
      <div>
        {groups.map((group, groupIndex) => (
          <section key={group.label} aria-labelledby={`hub-${module.id}-${group.label}`} className="mb-7">
            <div className={`mb-3 flex flex-wrap items-baseline gap-2.5 ${groupIndex === 0 ? '' : 'mt-[30px]'}`}>
              <h2
                id={`hub-${module.id}-${group.label}`}
                className="font-display text-[17px] font-semibold text-nexus-petrol"
              >
                {group.label}
              </h2>
              {module.id === 'fiscal' ? (
                <span className="ml-auto rounded-full bg-nexus-blue-bg px-2.5 py-[3px] text-xs font-bold text-nexus-petrol">
                  {group.items.length} {group.items.length > 1 ? 'funções' : 'função'}
                </span>
              ) : null}
            </div>
            <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
              {group.items.map((item) => (
                <Link key={item.id} to={item.path} className="nexus-fn-card group flex h-full flex-col">
                  <span className="ic text-white" style={{ backgroundColor: item.color }}>
                    <item.icon className="h-[22px] w-[22px]" aria-hidden />
                  </span>
                  <b className="block text-[15.5px] text-nexus-petrol">{item.label}</b>
                  <span className="mt-1 block text-[13px] leading-[1.5] text-muted-foreground">
                    {item.description}
                  </span>
                  <span className="mt-auto flex items-center gap-1 pt-3 text-[13px] font-semibold text-nexus-orange-strong">
                    Abrir
                    <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
                  </span>
                </Link>
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
