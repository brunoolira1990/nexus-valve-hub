import { Bell } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { notificacoesService } from '@/services/api/notificacoes';
import { cn } from '@/lib/utils';

/**
 * Sino do shell: só contagem e link para a página dedicada de notificações.
 * Alertas do PC continuam quando a permissão já foi concedida; pedir a
 * permissão é ação da página /notificacoes, não de um painel sobreposto.
 */
export const NotificacoesSino = () => {
  const navigate = useNavigate();
  const [count, setCount] = useState(0);
  const previousCountRef = useRef<number | null>(null);

  const refreshCount = useCallback(async () => {
    try {
      const nextCount = await notificacoesService.countNaoLidas();
      const previousCount = previousCountRef.current;
      setCount(nextCount);
      if (
        previousCount !== null &&
        nextCount > previousCount &&
        typeof window !== 'undefined' &&
        'Notification' in window &&
        window.Notification.permission === 'granted'
      ) {
        const response = await notificacoesService.listPaginated({
          page: 1,
          page_size: 1,
          lida: 'false',
          ordering: '-criado_em',
        });
        const latest = response.results[0];
        if (latest) {
          const desktopNotification = new window.Notification(latest.titulo, {
            body: latest.mensagem,
            tag: `nexus-notificacao-${latest.id}`,
          });
          desktopNotification.onclick = () => {
            window.focus();
            navigate(latest.url_destino || '/notificacoes');
            desktopNotification.close();
          };
        }
      }
      previousCountRef.current = nextCount;
    } catch {
      // O sino não pode bloquear o cabeçalho quando a sessão ou a rede falhar.
    }
  }, [navigate]);

  useEffect(() => {
    void refreshCount();
    const intervalId = window.setInterval(() => void refreshCount(), 60_000);
    return () => window.clearInterval(intervalId);
  }, [refreshCount]);

  const label = count > 0 ? `${count} notificações não lidas` : 'Notificações';

  return (
    <Link
      to="/notificacoes"
      title={label}
      aria-label={label}
      className="relative inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-[10px] border border-white/[.22] bg-white/[.07] text-white transition-colors hover:bg-white/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nexus-orange"
    >
      <Bell className="h-5 w-5" aria-hidden />
      {count > 0 ? (
        <span className="absolute -right-1 -top-1 min-w-[18px] rounded-full bg-nexus-orange px-1 text-center text-[10px] font-bold leading-[18px] text-white">
          {count > 99 ? '99+' : count}
        </span>
      ) : null}
    </Link>
  );
};

export default NotificacoesSino;
