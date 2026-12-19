import { NexusButton } from '@/components/nexus';

type Variant = 'primary' | 'outline' | 'secondary';

type Props = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  loading?: boolean;
};

/** Compatibilidade: a implementação visual é o botão oficial único. */
export function CadastroButton({ variant = 'primary', type = 'button', ...props }: Props) {
  return <NexusButton type={type} variant={variant} {...props} />;
}
