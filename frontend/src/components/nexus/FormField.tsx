import {
  cloneElement,
  isValidElement,
  useId,
  type ReactElement,
  type ReactNode,
} from 'react';
import { cn } from '@/lib/utils';

interface FormFieldProps {
  label?: ReactNode;
  htmlFor?: string;
  helperText?: ReactNode;
  error?: ReactNode;
  required?: boolean;
  children: ReactNode;
  className?: string;
}

type FieldElementProps = {
  id?: string;
  required?: boolean;
  'aria-invalid'?: boolean | 'true' | 'false';
  'aria-describedby'?: string;
};

/**
 * Campo oficial: label, obrigatoriedade, ajuda e erro ligados ao controle.
 * Quando o filho é um elemento único, injeta id/aria sem exigir repetição
 * em cada tela; controles compostos continuam responsáveis pelos próprios ids.
 */
export function FormField({
  label,
  htmlFor,
  helperText,
  error,
  required,
  children,
  className,
}: FormFieldProps) {
  const generatedId = useId().replace(/:/g, '');
  const childId = isValidElement(children)
    ? (children as ReactElement<FieldElementProps>).props.id
    : undefined;
  const fieldId = htmlFor ?? childId ?? `field-${generatedId}`;
  const helperId = helperText ? `${fieldId}-helper` : undefined;
  const errorId = error ? `${fieldId}-error` : undefined;
  const describedBy = [helperId, errorId].filter(Boolean).join(' ') || undefined;

  const control = isValidElement(children)
    ? cloneElement(children as ReactElement<FieldElementProps>, {
        id: fieldId,
        required: required ?? (children as ReactElement<FieldElementProps>).props.required,
        'aria-invalid': error
          ? true
          : (children as ReactElement<FieldElementProps>).props['aria-invalid'],
        'aria-describedby':
          [
            (children as ReactElement<FieldElementProps>).props['aria-describedby'],
            describedBy,
          ]
            .filter(Boolean)
            .join(' ') || undefined,
      })
    : children;

  return (
    <div className={cn('', className)}>
      {label ? (
        <label htmlFor={fieldId} className="nexus-label">
          {label}
          {required ? (
            <>
              <span className="ml-0.5 text-destructive" aria-hidden>
                *
              </span>
              <span className="sr-only"> (obrigatório)</span>
            </>
          ) : null}
        </label>
      ) : null}
      {control}
      {helperText ? (
        <p id={helperId} className="nexus-caption">
          {helperText}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} role="alert" className="mt-1.5 text-[12.5px] font-medium text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}

export function FormSection({
  title,
  description,
  children,
  columns = 2,
  className,
}: {
  title?: string;
  description?: string;
  children: ReactNode;
  columns?: 1 | 2 | 3;
  className?: string;
}) {
  return (
    <section className={cn('nexus-card rounded-lg space-y-4 p-6', className)}>
      {(title || description) && (
        <div>
          {title ? <h3 className="nexus-heading-md">{title}</h3> : null}
          {description ? <p className="nexus-caption mt-1">{description}</p> : null}
        </div>
      )}
      <div
        className={cn(
          'grid gap-[var(--form-gap)]',
          columns === 2 && 'md:grid-cols-2',
          columns === 3 && 'md:grid-cols-2 xl:grid-cols-3',
        )}
      >
        {children}
      </div>
    </section>
  );
}
