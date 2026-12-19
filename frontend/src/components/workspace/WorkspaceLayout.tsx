import type { ReactNode } from 'react';
import { ArrowLeft } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import { PageHeader, type BreadcrumbItem } from '@/components/PageHeader';
import { NexusButton } from '@/components/nexus';
import { ErrorState } from '@/components/pattern/PageStates';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { cn } from '@/lib/utils';

export type WorkspaceLayoutProps = {
  title: string;
  subtitle?: string;
  breadcrumbs?: BreadcrumbItem[];
  actions?: ReactNode;
  onSave?: () => void;
  onClose?: () => void;
  saving?: boolean;
  saveLabel?: string;
  closeLabel?: string;
  error?: string | null;
  status?: ReactNode;
  meta?: { label: string; value: ReactNode; className?: string }[];
  /** Histórico/meta lateral no desktop; no mobile vira seção abaixo, sem drawer. */
  rail?: ReactNode;
  tabs: {
    value: string;
    label: string;
    icon?: LucideIcon;
    content: ReactNode;
  }[];
  defaultTab?: string;
  activeTab?: string;
  onTabChange?: (value: string) => void;
  className?: string;
};

/**
 * Workspace oficial: cabeçalho do registro, status/meta, abas no topo e
 * histórico sem overlay. WorkspaceLayout é o nome histórico do mesmo contrato.
 */
export function WorkspaceShell({
  title,
  subtitle,
  breadcrumbs,
  actions,
  onSave,
  onClose,
  saving = false,
  saveLabel = 'Salvar',
  closeLabel = 'Voltar',
  error,
  status,
  meta,
  rail,
  tabs,
  defaultTab,
  activeTab,
  onTabChange,
  className,
}: WorkspaceLayoutProps) {
  const content = (
    <Tabs
      value={activeTab}
      defaultValue={activeTab ? undefined : (defaultTab ?? tabs[0]?.value)}
      onValueChange={onTabChange}
      className="flex min-h-0 flex-col"
    >
      <TabsList className="w-full justify-start overflow-x-auto whitespace-nowrap">
        {tabs.map((tab) => (
          <TabsTrigger key={tab.value} value={tab.value} className="inline-flex items-center gap-2">
            {tab.icon ? <tab.icon className="h-4 w-4" aria-hidden /> : null}
            {tab.label}
          </TabsTrigger>
        ))}
      </TabsList>
      <div className="nexus-card mt-3.5 min-h-0 flex-1 p-5 sm:p-6">
        {tabs.map((tab) => (
          <TabsContent key={tab.value} value={tab.value} className="mt-0">
            {tab.content}
          </TabsContent>
        ))}
      </div>
    </Tabs>
  );

  return (
    <div className={cn('space-y-4', className)}>
      <PageHeader
        title={title}
        description={subtitle}
        breadcrumbs={breadcrumbs}
        badges={status}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {onClose ? (
              <NexusButton type="button" variant="outline" onClick={onClose}>
                <ArrowLeft className="h-4 w-4" aria-hidden />
                {closeLabel}
              </NexusButton>
            ) : null}
            {actions}
            {onSave ? (
              <NexusButton type="button" variant="primary" onClick={onSave} loading={saving}>
                {saving ? 'Salvando…' : saveLabel}
              </NexusButton>
            ) : null}
          </div>
        }
      />

      {error ? <ErrorState title="Não foi possível concluir" message={error} /> : null}

      {meta && meta.length > 0 ? (
        <dl className="nexus-card grid grid-cols-2 gap-x-4 gap-y-3.5 px-5 py-4 lg:grid-cols-4">
          {meta.map((item, index) => (
            <div key={index} className={cn('min-w-0', item.className)}>
              <dt className="text-[13.5px] font-semibold text-muted-foreground">{item.label}</dt>
              <dd className="mt-0.5 truncate text-[14.5px] font-medium text-foreground">{item.value}</dd>
            </div>
          ))}
        </dl>
      ) : null}

      {rail ? (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="min-w-0">{content}</div>
          <aside className="min-w-0 lg:sticky lg:top-4" aria-label="Histórico e informações do registro">
            {rail}
          </aside>
        </div>
      ) : (
        content
      )}
    </div>
  );
}

export const WorkspaceLayout = WorkspaceShell;
