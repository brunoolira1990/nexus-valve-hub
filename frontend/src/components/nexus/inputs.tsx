import { cn } from '@/lib/utils';

interface SearchInputProps {
  value?: string;
  onChange: (value: string) => void;
  placeholder?: string;
  className?: string;
}

export function SearchInput({ value, onChange, placeholder = 'Buscar…', className }: SearchInputProps) {
  return (
    <div className={cn('relative w-full sm:w-56', className)}>
      <input
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        aria-label={placeholder}
        className="h-11 w-full min-w-0 rounded-[10px] border border-border bg-card px-3.5 outline-none placeholder:text-muted-foreground focus:border-nexus-orange"
      />
    </div>
  );
}

export function TextInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={cn('erp-input', props.className)} />;
}

export function PasswordInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input type="password" {...props} className={cn('erp-input', props.className)} />;
}

export function NumberInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input type="number" {...props} className={cn('erp-input', props.className)} />;
}

export function CurrencyInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input inputMode="decimal" {...props} className={cn('erp-input nexus-numeric', props.className)} />;
}

export function DateInput(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input type="date" {...props} className={cn('erp-input', props.className)} />;
}

export function SelectInput(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={cn('erp-select', props.className)} />;
}

export function TextareaInput(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      {...props}
      className={cn(
        'flex min-h-[80px] w-full rounded-[10px] border border-input bg-card px-[13px] py-2.5 text-sm placeholder:text-muted-foreground focus-visible:border-nexus-orange focus-visible:outline-none focus-visible:ring-[3px] focus-visible:ring-nexus-orange/20 disabled:cursor-not-allowed disabled:opacity-50',
        props.className,
      )}
    />
  );
}
