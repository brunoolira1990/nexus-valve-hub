import { forwardRef } from 'react';
import { cn } from '@/lib/utils';
import { FormField } from '@/components/nexus/FormField';
import { normalizeOperationalInput, shouldNormalizeOperationalByType } from '@/lib/textNormalize';

type Props = React.ComponentPropsWithoutRef<'input'> & {
  label: string;
  error?: string;
  helperText?: string;
  /** Classes no wrapper (ex.: `md:col-span-2` em grids). */
  inputClassName?: string;
  operationalUpper?: boolean;
};

export const InputField = forwardRef<HTMLInputElement, Props>(
  ({ label, error, helperText, className, id, inputClassName, operationalUpper, onChange, required, ...props }, ref) => {
    const inputId = id ?? props.name;
    const normalize = Boolean(operationalUpper) && shouldNormalizeOperationalByType(props.type);
    return (
      <FormField
        label={label}
        htmlFor={inputId}
        error={error}
        helperText={helperText}
        required={required}
        className={cn('w-full', className)}
      >
        <input
          ref={ref}
          id={inputId}
          required={required}
          className={cn('erp-input w-full', inputClassName)}
          {...props}
          onChange={(e) => {
            if (normalize) e.target.value = normalizeOperationalInput(e.target.value);
            onChange?.(e);
          }}
        />
      </FormField>
    );
  },
);
InputField.displayName = 'InputField';
