import type { ReactNode } from 'react';
import { FormField } from '@/components/nexus/FormField';

type WorkspaceFieldProps = {
  label: string;
  required?: boolean;
  help?: string;
  error?: string;
  children: ReactNode;
  className?: string;
};

/** Campo de workspace delega ao FormField oficial. */
export function WorkspaceField({ label, required, help, error, children, className }: WorkspaceFieldProps) {
  return (
    <FormField label={label} required={required} helperText={help} error={error} className={className}>
      {children}
    </FormField>
  );
}
