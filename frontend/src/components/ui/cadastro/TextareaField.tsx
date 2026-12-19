import { forwardRef } from 'react';
import { cn } from '@/lib/utils';
import { FormField } from '@/components/nexus/FormField';
import { normalizeOperationalInput } from '@/lib/textNormalize';

type Props = React.ComponentPropsWithoutRef<'textarea'> & {
  label: string;
  error?: string;
  helperText?: string;
  operationalUpper?: boolean;
  wrapperClassName?: string;
};

export const TextareaField = forwardRef<HTMLTextAreaElement, Props>(
  ({ label, error, helperText, className, wrapperClassName, id, operationalUpper, onChange, required, ...props }, ref) => {
    const tid = id ?? props.name;
    return (
      <FormField
        label={label}
        htmlFor={tid}
        error={error}
        helperText={helperText}
        required={required}
        className={cn('w-full md:col-span-2', wrapperClassName)}
      >
        <textarea
          ref={ref}
          id={tid}
          required={required}
          className={cn('erp-input min-h-[120px]', className)}
          {...props}
          onChange={(e) => {
            if (operationalUpper) e.target.value = normalizeOperationalInput(e.target.value);
            onChange?.(e);
          }}
        />
      </FormField>
    );
  },
);
TextareaField.displayName = 'TextareaField';
