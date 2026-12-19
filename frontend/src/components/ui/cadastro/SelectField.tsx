import { forwardRef } from 'react';
import { cn } from '@/lib/utils';
import { FormField } from '@/components/nexus/FormField';

export type SelectOption = { value: string; label: string };

type Props = React.ComponentPropsWithoutRef<'select'> & {
  label: string;
  error?: string;
  helperText?: string;
  options: readonly SelectOption[];
  placeholder?: string;
  wrapperClassName?: string;
};

export const SelectField = forwardRef<HTMLSelectElement, Props>(
  ({ label, error, helperText, className, wrapperClassName, id, options, placeholder, required, ...props }, ref) => {
    const selectId = id ?? props.name;
    return (
      <FormField
        label={label}
        htmlFor={selectId}
        error={error}
        helperText={helperText}
        required={required}
        className={cn('w-full', wrapperClassName)}
      >
        <select
          ref={ref}
          id={selectId}
          required={required}
          className={cn('erp-select', className)}
          {...props}
        >
          {placeholder != null ? <option value="">{placeholder}</option> : null}
          {options.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      </FormField>
    );
  },
);
SelectField.displayName = 'SelectField';
