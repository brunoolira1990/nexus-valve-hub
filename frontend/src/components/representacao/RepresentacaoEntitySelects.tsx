import { useCallback, useEffect, useState } from 'react';
import { ExternalLink, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import { AsyncAutocomplete } from '@/components/ui/AsyncAutocomplete';
import { formatCnpjDisplay } from '@/lib/cnpj';
import { labelClienteSelecionado, labelFornecedorSelecionado } from '@/lib/comercialAutocomplete';
import { clientesService } from '@/services/api/clientes';
import { empresasService } from '@/services/api/empresas';
import { fornecedoresService } from '@/services/api/fornecedores';
import { representadasService } from '@/services/api/representacao';
import type { Cliente, Empresa, Fornecedor } from '@/types';
import type { EmpresaRepresentada } from '@/types/representacao';

function formatDoc(doc: string): string {
  const digits = (doc || '').replace(/\D/g, '');
  if (digits.length === 11) {
    return `${digits.slice(0, 3)}.${digits.slice(3, 6)}.${digits.slice(6, 9)}-${digits.slice(9)}`;
  }
  return formatCnpjDisplay(doc);
}

function labelRepresentada(r: EmpresaRepresentada): string {
  const nome = (r.razao_social || r.nome_fantasia || `#${r.id}`).trim();
  const cnpj = (r.cnpj || '').trim();
  return cnpj ? `${nome} — ${formatCnpjDisplay(cnpj)}` : nome;
}

function labelEmpresa(e: Empresa): string {
  const nome = (e.razao_social || e.nome_fantasia || `#${e.id}`).trim();
  const cnpj = (e.cnpj || '').trim();
  return cnpj ? `${nome} — ${formatCnpjDisplay(cnpj)}` : nome;
}

/**
 * Re-executa uma atualização silenciosa quando o usuário volta para a aba após
 * abrir um atalho de cadastro (`/fornecedores/novo`, `/clientes/novo`, etc.).
 */
function useReturnFromShortcutReload(active: boolean, onReturn?: () => void) {
  useEffect(() => {
    if (!active || !onReturn) return;
    const handleFocus = () => onReturn();
    const handleVisibility = () => {
      if (document.visibilityState === 'visible') onReturn();
    };
    window.addEventListener('focus', handleFocus);
    document.addEventListener('visibilitychange', handleVisibility);
    return () => {
      window.removeEventListener('focus', handleFocus);
      document.removeEventListener('visibilitychange', handleVisibility);
    };
  }, [active, onReturn]);
}

export interface FornecedorRepresentacaoSelectProps {
  valueId: number | null;
  selectedFornecedor: Fornecedor | null;
  disabled?: boolean;
  placeholder?: string;
  showShortcutAction?: boolean;
  onSelect: (fornecedor: Fornecedor) => void;
  onClear: () => void;
  onRefreshSelected?: () => void;
}

export function FornecedorRepresentacaoSelect({
  valueId,
  selectedFornecedor,
  disabled = false,
  placeholder = 'Buscar fornecedor por razão social, nome fantasia ou CNPJ...',
  showShortcutAction = true,
  onSelect,
  onClear,
  onRefreshSelected,
}: FornecedorRepresentacaoSelectProps) {
  const [aguardandoRetorno, setAguardandoRetorno] = useState(false);

  const handleReturn = useCallback(() => {
    setAguardandoRetorno(false);
    onRefreshSelected?.();
  }, [onRefreshSelected]);

  useReturnFromShortcutReload(aguardandoRetorno, handleReturn);

  const buscar = useCallback(
    (term: string, limit?: number) => fornecedoresService.search(term, limit ?? 25),
    [],
  );

  return (
    <div className="space-y-1.5">
      <AsyncAutocomplete<Fornecedor>
        wrapClassName="w-full"
        value={valueId}
        selectedOption={selectedFornecedor}
        placeholder={placeholder}
        disabled={disabled}
        minChars={2}
        limit={25}
        emptyMessage="Nenhum fornecedor encontrado."
        search={buscar}
        getOptionValue={(f) => f.id}
        getOptionLabel={labelFornecedorSelecionado}
        renderOption={(f) => {
          const fantasia = (f.nome_fantasia || '').trim();
          const cnpj = (f.cnpj || '').trim();
          return (
            <div>
              <div className="font-medium leading-snug">{f.razao_social}</div>
              {fantasia && fantasia !== (f.razao_social || '').trim() ? (
                <div className="text-xs text-muted-foreground">{fantasia}</div>
              ) : null}
              {cnpj ? (
                <div className="text-xs text-muted-foreground tabular-nums">
                  {formatCnpjDisplay(cnpj)}
                  {f.cidade || f.uf ? ` · ${[f.cidade, f.uf].filter(Boolean).join('/')}` : ''}
                </div>
              ) : null}
            </div>
          );
        }}
        renderListFooter={() => (
          <div className="px-2 py-2">
            <Link
              to="/fornecedores/novo"
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => setAguardandoRetorno(true)}
              className="flex items-center justify-between rounded-md border border-dashed border-primary/40 bg-primary/5 px-2.5 py-2 text-sm font-medium text-primary hover:bg-primary/10"
            >
              <span>Não encontrou? Cadastrar novo fornecedor</span>
              <ExternalLink className="h-3.5 w-3.5 shrink-0" />
            </Link>
          </div>
        )}
        onChange={(id, opt) => {
          if (id == null || !opt) {
            onClear();
            return;
          }
          onSelect(opt);
        }}
      />
      {showShortcutAction && !disabled ? (
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
          <span>
            Ainda não cadastrado no ERP?{' '}
            <Link
              to="/fornecedores/novo"
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => setAguardandoRetorno(true)}
              className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
            >
              Cadastrar novo fornecedor
              <ExternalLink className="h-3 w-3" />
            </Link>
          </span>
          {valueId && onRefreshSelected ? (
            <button
              type="button"
              onClick={onRefreshSelected}
              className="inline-flex items-center gap-1 text-primary hover:underline"
            >
              <RefreshCw className="h-3 w-3" />
              Recarregar dados do fornecedor
            </button>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

export interface ClienteRepresentacaoSelectProps {
  valueId: number | null;
  selectedCliente: Cliente | null;
  disabled?: boolean;
  placeholder?: string;
  showShortcutAction?: boolean;
  shortcutLabel?: string;
  onSelect: (cliente: Cliente) => void;
  onClear: () => void;
  onRefreshSelected?: () => void;
}

export function ClienteRepresentacaoSelect({
  valueId,
  selectedCliente,
  disabled = false,
  placeholder = 'Buscar cliente por razão social, nome fantasia ou CNPJ/CPF...',
  showShortcutAction = true,
  shortcutLabel = 'Cadastrar novo cliente',
  onSelect,
  onClear,
  onRefreshSelected,
}: ClienteRepresentacaoSelectProps) {
  const [aguardandoRetorno, setAguardandoRetorno] = useState(false);

  const handleReturn = useCallback(() => {
    setAguardandoRetorno(false);
    onRefreshSelected?.();
  }, [onRefreshSelected]);

  useReturnFromShortcutReload(aguardandoRetorno, handleReturn);

  const buscar = useCallback(
    (term: string, limit?: number) => clientesService.search(term, limit ?? 25),
    [],
  );

  return (
    <div className="space-y-1.5">
      <AsyncAutocomplete<Cliente>
        wrapClassName="w-full"
        value={valueId}
        selectedOption={selectedCliente}
        placeholder={placeholder}
        disabled={disabled}
        minChars={2}
        limit={25}
        emptyMessage="Nenhum cliente encontrado."
        search={buscar}
        getOptionValue={(c) => c.id}
        getOptionLabel={labelClienteSelecionado}
        renderOption={(c) => {
          const fantasia = (c.nome_fantasia || '').trim();
          const doc = (c.cnpj || '').trim();
          return (
            <div>
              <div className="font-medium leading-snug">{c.razao_social}</div>
              {fantasia && fantasia !== (c.razao_social || '').trim() ? (
                <div className="text-xs text-muted-foreground">{fantasia}</div>
              ) : null}
              {doc ? (
                <div className="text-xs text-muted-foreground tabular-nums">
                  {formatDoc(doc)}
                  {c.cidade || c.uf ? ` · ${[c.cidade, c.uf].filter(Boolean).join('/')}` : ''}
                </div>
              ) : null}
            </div>
          );
        }}
        renderListFooter={() => (
          <div className="px-2 py-2">
            <Link
              to="/clientes/novo"
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => setAguardandoRetorno(true)}
              className="flex items-center justify-between rounded-md border border-dashed border-primary/40 bg-primary/5 px-2.5 py-2 text-sm font-medium text-primary hover:bg-primary/10"
            >
              <span>Não encontrou? {shortcutLabel}</span>
              <ExternalLink className="h-3.5 w-3.5 shrink-0" />
            </Link>
          </div>
        )}
        onChange={(id, opt) => {
          if (id == null || !opt) {
            onClear();
            return;
          }
          onSelect(opt);
        }}
      />
      {showShortcutAction && !disabled ? (
        <div className="text-xs text-muted-foreground">
          Cliente ainda não cadastrado?{' '}
          <Link
            to="/clientes/novo"
            target="_blank"
            rel="noopener noreferrer"
            onClick={() => setAguardandoRetorno(true)}
            className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
          >
            {shortcutLabel}
            <ExternalLink className="h-3 w-3" />
          </Link>
        </div>
      ) : null}
    </div>
  );
}

export interface RepresentadaSearchSelectProps {
  valueId: number | null;
  selectedRepresentada: EmpresaRepresentada | null;
  disabled?: boolean;
  placeholder?: string;
  showShortcutAction?: boolean;
  onSelect: (rep: EmpresaRepresentada) => void;
  onClear: () => void;
  onRefreshSelected?: () => void;
}

export function RepresentadaSearchSelect({
  valueId,
  selectedRepresentada,
  disabled = false,
  placeholder = 'Buscar empresa representada por razão social, fantasia ou CNPJ...',
  showShortcutAction = true,
  onSelect,
  onClear,
  onRefreshSelected,
}: RepresentadaSearchSelectProps) {
  const [aguardandoRetorno, setAguardandoRetorno] = useState(false);

  const handleReturn = useCallback(() => {
    setAguardandoRetorno(false);
    onRefreshSelected?.();
  }, [onRefreshSelected]);

  useReturnFromShortcutReload(aguardandoRetorno, handleReturn);

  const buscar = useCallback(
    (term: string, limit?: number) => representadasService.search(term, limit ?? 25),
    [],
  );

  return (
    <div className="space-y-1.5">
      <AsyncAutocomplete<EmpresaRepresentada>
        wrapClassName="w-full"
        value={valueId}
        selectedOption={selectedRepresentada}
        placeholder={placeholder}
        disabled={disabled}
        minChars={2}
        limit={25}
        emptyMessage="Nenhuma empresa representada encontrada."
        search={buscar}
        getOptionValue={(r) => r.id}
        getOptionLabel={labelRepresentada}
        renderOption={(r) => {
          const fantasia = (r.nome_fantasia || '').trim();
          const cnpj = (r.cnpj || '').trim();
          return (
            <div>
              <div className="font-medium leading-snug">{r.razao_social}</div>
              {fantasia && fantasia !== (r.razao_social || '').trim() ? (
                <div className="text-xs text-muted-foreground">{fantasia}</div>
              ) : null}
              {cnpj ? (
                <div className="text-xs text-muted-foreground tabular-nums">
                  {formatCnpjDisplay(cnpj)}
                  {r.cidade || r.uf ? ` · ${[r.cidade, r.uf].filter(Boolean).join('/')}` : ''}
                </div>
              ) : null}
            </div>
          );
        }}
        renderListFooter={() => (
          <div className="px-2 py-2">
            <Link
              to="/representacao/representadas/nova"
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => setAguardandoRetorno(true)}
              className="flex items-center justify-between rounded-md border border-dashed border-primary/40 bg-primary/5 px-2.5 py-2 text-sm font-medium text-primary hover:bg-primary/10"
            >
              <span>Não encontrou? Cadastrar nova representada</span>
              <ExternalLink className="h-3.5 w-3.5 shrink-0" />
            </Link>
          </div>
        )}
        onChange={(id, opt) => {
          if (id == null || !opt) {
            onClear();
            return;
          }
          onSelect(opt);
        }}
      />
      {showShortcutAction && !disabled ? (
        <div className="text-xs text-muted-foreground">
          Representada ainda não cadastrada?{' '}
          <Link
            to="/representacao/representadas/nova"
            target="_blank"
            rel="noopener noreferrer"
            onClick={() => setAguardandoRetorno(true)}
            className="inline-flex items-center gap-1 font-medium text-primary hover:underline"
          >
            Cadastrar nova representada
            <ExternalLink className="h-3 w-3" />
          </Link>
        </div>
      ) : null}
    </div>
  );
}

export interface EmpresaRepresentacaoSelectProps {
  valueId: number | null;
  selectedEmpresa: Empresa | null;
  disabled?: boolean;
  placeholder?: string;
  onSelect: (empresa: Empresa) => void;
  onClear: () => void;
}

export function EmpresaRepresentacaoSelect({
  valueId,
  selectedEmpresa,
  disabled = false,
  placeholder = 'Buscar empresa representante por razão social ou CNPJ...',
  onSelect,
  onClear,
}: EmpresaRepresentacaoSelectProps) {
  const buscar = useCallback(async (term: string, limit?: number) => {
    const lista = await empresasService.getAll({ search: term, limit: limit ?? 25 });
    const q = term.trim().toLowerCase();
    const qDigits = q.replace(/\D/g, '');
    if (!q) return lista;
    return lista.filter((emp) => {
      const razao = (emp.razao_social || '').toLowerCase();
      const fantasia = (emp.nome_fantasia || '').toLowerCase();
      const cnpj = (emp.cnpj || '').replace(/\D/g, '');
      return razao.includes(q) || fantasia.includes(q) || (qDigits.length > 0 && cnpj.includes(qDigits));
    });
  }, []);

  return (
    <AsyncAutocomplete<Empresa>
      wrapClassName="w-full"
      value={valueId}
      selectedOption={selectedEmpresa}
      placeholder={placeholder}
      disabled={disabled}
      minChars={1}
      limit={25}
      emptyMessage="Nenhuma empresa encontrada."
      search={buscar}
      getOptionValue={(e) => e.id}
      getOptionLabel={labelEmpresa}
      renderOption={(e) => {
        const fantasia = (e.nome_fantasia || '').trim();
        const cnpj = (e.cnpj || '').trim();
        return (
          <div>
            <div className="font-medium leading-snug">{e.razao_social}</div>
            {fantasia && fantasia !== (e.razao_social || '').trim() ? (
              <div className="text-xs text-muted-foreground">{fantasia}</div>
            ) : null}
            {cnpj ? (
              <div className="text-xs text-muted-foreground tabular-nums">{formatCnpjDisplay(cnpj)}</div>
            ) : null}
          </div>
        );
      }}
      onChange={(id, opt) => {
        if (id == null || !opt) {
          onClear();
          return;
        }
        onSelect(opt);
      }}
    />
  );
}
