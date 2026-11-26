import React, { useState, useEffect } from 'react';
import { Zap, Sparkles, Cpu, Bot, Brain, ChevronDown, Check, Lock, X } from 'lucide-react';
import api from '../../services/api';

export const AI_MODELS = [
  { id: 'gemini', name: 'Gemini', subtitle: '2.5 Flash', badge: '1M+ Context', icon: Sparkles, color: 'cyan' },
  { id: 'groq', name: 'Grok', subtitle: 'Llama 3.3 / OSS-120B', badge: 'Ultra Fast', icon: Zap, color: 'amber' },
  { id: 'openai', name: 'ChatGPT', subtitle: 'GPT-4o', badge: 'OpenAI', icon: Brain, color: 'green' },
  { id: 'claude', name: 'Claude', subtitle: 'claude-opus-4-5', badge: 'Anthropic', icon: Bot, color: 'purple' },
];

const COLOR_MAP = {
  amber: { ring: 'ring-amber-500', bg: 'bg-amber-500/20', text: 'text-amber-300', border: 'border-amber-500/40' },
  cyan: { ring: 'ring-cyan-500', bg: 'bg-cyan-500/20', text: 'text-cyan-300', border: 'border-cyan-500/40' },
  green: { ring: 'ring-green-500', bg: 'bg-green-500/20', text: 'text-green-300', border: 'border-green-500/40' },
  purple: { ring: 'ring-purple-500', bg: 'bg-purple-500/20', text: 'text-purple-300', border: 'border-purple-500/40' },
};

const DEFAULT_FALLBACK = AI_MODELS.map((m) => ({
  ...m,
  enabled: m.id === 'groq' || m.id === 'gemini',
}));

export async function fetchAvailableModels() {
  try {
    const res = await api.get('/models/available');
    return res.data?.models || DEFAULT_FALLBACK;
  } catch {
    return DEFAULT_FALLBACK;
  }
}

function mergeModels(available) {
  return AI_MODELS.map((m) => {
    const remote = available.find((a) => a.id === m.id);
    return {
      ...m,
      subtitle: remote?.subtitle || m.subtitle,
      enabled: remote ? Boolean(remote.enabled) : m.id === 'groq' || m.id === 'gemini',
    };
  });
}

// Centered modal popup to pick an AI model before generation (or from Agent tab)
export const ModelPickerPopup = ({
  currentModel,
  onSelect,
  onClose,
  title = 'Select AI Model',
  subtitle = 'Choose which model will power this generation',
}) => {
  const [models, setModels] = useState(DEFAULT_FALLBACK);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    fetchAvailableModels().then((available) => {
      if (mounted) {
        setModels(mergeModels(available));
        setLoading(false);
      }
    });
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    const handleKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', handleKey);
    return () => document.removeEventListener('keydown', handleKey);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center bg-black/75 backdrop-blur-sm p-4 animate-in fade-in"
      onClick={onClose}
    >
      <div
        className="w-full max-w-sm bg-slate-900 border border-slate-700 rounded-3xl shadow-2xl shadow-black/60 overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
          <div>
            <p className="text-sm font-bold text-white flex items-center gap-2">
              <Cpu className="w-4 h-4 text-brand-400" />
              {title}
            </p>
            <p className="text-[11px] text-slate-400 mt-0.5">{subtitle}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-3 space-y-1.5">
          {models.map((m) => {
            const Icon = m.icon;
            const c = COLOR_MAP[m.color];
            const isSelected = currentModel === m.id;
            return (
              <button
                key={m.id}
                type="button"
                disabled={!m.enabled || loading}
                onClick={() => {
                  if (m.enabled) {
                    localStorage.setItem('adapt_ai_model', m.id);
                    onSelect(m.id);
                    onClose();
                  }
                }}
                className={`w-full flex items-center gap-3 px-3.5 py-3 rounded-2xl text-left transition-all duration-150 ${
                  !m.enabled
                    ? 'opacity-45 cursor-not-allowed bg-slate-950/40 border border-slate-800/60'
                    : 'cursor-pointer hover:bg-slate-800 border border-transparent'
                } ${isSelected && m.enabled ? `${c.bg} ${c.border} border ring-1 ${c.ring}/30` : ''}`}
              >
                <div
                  className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${
                    isSelected && m.enabled ? c.bg : 'bg-slate-800'
                  }`}
                >
                  <Icon className={`w-4 h-4 ${isSelected && m.enabled ? c.text : 'text-slate-400'}`} />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span className={`text-xs font-bold ${isSelected && m.enabled ? c.text : 'text-slate-100'}`}>
                      {m.name}
                    </span>
                    {!m.enabled && <Lock className="w-3 h-3 text-slate-500" />}
                    {isSelected && m.enabled && <Check className={`w-3.5 h-3.5 ${c.text}`} />}
                  </div>
                  <span className="text-[11px] text-slate-400 truncate block">{m.subtitle}</span>
                </div>
                <span
                  className={`text-[10px] px-2 py-0.5 rounded-lg font-mono shrink-0 ${
                    m.enabled
                      ? isSelected
                        ? `${c.bg} ${c.text}`
                        : 'bg-slate-800 text-slate-400'
                      : 'bg-slate-800/80 text-slate-500'
                  }`}
                >
                  {m.enabled ? m.badge : 'API Key Missing'}
                </span>
              </button>
            );
          })}
        </div>

        <div className="px-5 py-3 border-t border-slate-800 flex items-center justify-between bg-slate-950/40">
          <p className="text-[10px] text-slate-500">Locked models require an API key in backend/.env</p>
          <button
            type="button"
            onClick={onClose}
            className="px-3 py-1 rounded-lg text-[11px] font-semibold text-slate-400 hover:text-white hover:bg-slate-800 transition"
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
};

// ModelSelector — used in the Agent tab so the user can choose the active Agent model
export const ModelSelector = ({ value = 'groq', onChange, className = '' }) => {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    fetchAvailableModels().then((available) => {
      const merged = mergeModels(available);
      const selectedObj = merged.find((m) => m.id === value);
      if (!selectedObj || !selectedObj.enabled) {
        const firstEnabled = merged.find((m) => m.enabled);
        if (firstEnabled && onChange && firstEnabled.id !== value) {
          localStorage.setItem('adapt_ai_model', firstEnabled.id);
          onChange(firstEnabled.id);
        }
      }
    });
  }, [value, onChange]);

  const current = AI_MODELS.find((m) => m.id === value) || AI_MODELS[0];
  const c = COLOR_MAP[current.color];
  const Icon = current.icon;

  const handleSelect = (id) => {
    localStorage.setItem('adapt_ai_model', id);
    if (onChange) onChange(id);
    setOpen(false);
  };

  return (
    <div className={`relative ${className}`}>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border text-xs font-semibold transition-all ${c.bg} ${c.border} ${c.text} hover:brightness-110`}
      >
        <Icon className="w-3.5 h-3.5" />
        <span>Model: {current.name}</span>
        <ChevronDown className="w-3 h-3" />
      </button>
      {open && (
        <ModelPickerPopup
          currentModel={value}
          onSelect={handleSelect}
          onClose={() => setOpen(false)}
          title="Select Agent AI Model"
          subtitle="Choose which model powers the Supervisor Agent"
        />
      )}
    </div>
  );
};
