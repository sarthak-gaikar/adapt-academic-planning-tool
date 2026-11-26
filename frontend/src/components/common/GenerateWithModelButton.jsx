import React, { useState } from 'react';
import { Sparkles, Loader2 } from 'lucide-react';
import { ModelPickerPopup } from './ModelSelector';

// A button that opens the AI model picker popup, then calls onGenerate(selectedModel)
export const GenerateWithModelButton = ({
  onGenerate,          // (modelId: string) => void
  currentModel,        // currently selected model id
  onModelChange,       // (modelId: string) => void
  disabled = false,
  loading = false,
  label = 'Generate',
  className = '',
  buttonClassName = '',
  icon: CustomIcon,
}) => {
  const [popupOpen, setPopupOpen] = useState(false);

  const handleModelSelect = (modelId) => {
    localStorage.setItem('adapt_ai_model', modelId);
    if (onModelChange) onModelChange(modelId);
    setPopupOpen(false);
    onGenerate(modelId);
  };

  const Icon = CustomIcon || Sparkles;

  return (
    <>
      <button
        type="button"
        disabled={disabled}
        onClick={() => setPopupOpen(true)}
        className={
          buttonClassName ||
          `inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 disabled:opacity-50 active:scale-95 text-white text-xs font-semibold transition shadow-lg shadow-brand-500/20 ${className}`
        }
      >
        {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Icon className="w-3.5 h-3.5" />}
        <span>{label}</span>
      </button>
      {popupOpen && (
        <ModelPickerPopup
          currentModel={currentModel}
          onSelect={handleModelSelect}
          onClose={() => setPopupOpen(false)}
        />
      )}
    </>
  );
};
