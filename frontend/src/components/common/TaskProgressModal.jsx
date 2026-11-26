import React, { useEffect, useState, useRef } from 'react';
import { Loader2, CheckCircle2, XCircle, Sparkles } from 'lucide-react';
import api from '../../services/api';

const PROGRESS_PHASES = [
  { at: 15, msg: 'Initializing generation pipeline & RAG grounding...' },
  { at: 35, msg: 'Synthesizing structured OBE items with AI models...' },
  { at: 60, msg: 'Applying Bloom taxonomy & institutional rubrics...' },
  { at: 80, msg: 'Running deterministic validation & integrity gates...' },
  { at: 92, msg: 'Finalizing database records and traceability links...' },
];

export const TaskProgressModal = ({ taskId, title, onComplete, onClose }) => {
  const [task, setTask] = useState(null);
  const [error, setError] = useState(null);
  const [simulatedProgress, setSimulatedProgress] = useState(12);
  const [phaseMsg, setPhaseMsg] = useState('Initiating background process...');
  const completedRef = useRef(false);

  // Poll task status from API
  useEffect(() => {
    if (!taskId || taskId === 'starting') {
      setSimulatedProgress(15);
      setPhaseMsg('Contacting server & starting background task...');
      return;
    }

    let isMounted = true;
    completedRef.current = false;

    const fetchStatus = async () => {
      try {
        const res = await api.get(`/tasks/${taskId}`);
        if (!isMounted) return;
        setTask(res.data);

        if (res.data.status === 'COMPLETED' && !completedRef.current) {
          completedRef.current = true;
          setSimulatedProgress(100);
          setPhaseMsg('Operation completed and validated successfully!');
          setTimeout(() => {
            if (isMounted && onComplete) onComplete(res.data.result);
          }, 600);
        } else if (res.data.status === 'FAILED') {
          setError(res.data.error || 'Operation failed');
        }
      } catch (err) {
        if (!isMounted) return;
        setError('Could not fetch task status');
      }
    };

    // Immediate first fetch
    fetchStatus();

    const interval = setInterval(fetchStatus, 1000);

    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, [taskId]);

  // Smoothly increment simulated progress while task is in flight
  useEffect(() => {
    if (!taskId || task?.status === 'COMPLETED' || task?.status === 'FAILED' || !!error) {
      return;
    }

    const timer = setInterval(() => {
      setSimulatedProgress((prev) => {
        if (prev >= 92) return prev;
        const next = prev + Math.max(1, (90 - prev) * 0.12);
        
        // Update phase message based on progress
        const currentPhase = [...PROGRESS_PHASES].reverse().find((p) => next >= p.at);
        if (currentPhase) {
          setPhaseMsg(currentPhase.msg);
        }
        return next;
      });
    }, 700);

    return () => clearInterval(timer);
  }, [taskId, task?.status, error]);

  if (!taskId) return null;

  const isCompleted = task?.status === 'COMPLETED';
  const isFailed = task?.status === 'FAILED' || !!error;
  const rawProgress = task?.progress || 0;
  const displayProgress = isCompleted ? 100 : Math.max(simulatedProgress, rawProgress);
  const displayMessage = isCompleted
    ? 'Operation completed and validated successfully!'
    : isFailed
    ? 'Generation failed'
    : task?.message || phaseMsg;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4 animate-in fade-in duration-200">
      <div className="bg-slate-900 border border-slate-800 rounded-3xl w-full max-w-md p-6 shadow-2xl relative overflow-hidden">
        {/* Ambient glow */}
        <div className="absolute -top-24 -right-24 w-48 h-48 bg-brand-500/15 rounded-full blur-3xl pointer-events-none" />

        <div className="flex items-center gap-3 mb-4">
          <div
            className={`p-3 rounded-2xl ${
              isCompleted
                ? 'bg-emerald-500/20 text-emerald-400'
                : isFailed
                ? 'bg-red-500/20 text-red-400'
                : 'bg-brand-500/10 text-brand-400 animate-pulse'
            }`}
          >
            {isCompleted ? (
              <CheckCircle2 className="w-6 h-6" />
            ) : isFailed ? (
              <XCircle className="w-6 h-6" />
            ) : (
              <Loader2 className="w-6 h-6 animate-spin text-brand-400" />
            )}
          </div>
          <div>
            <h3 className="font-bold text-white text-base">{title || 'AI Agent Operation'}</h3>
            <p className="text-xs text-slate-400">
              {isFailed ? 'Execution halted' : task?.operation || 'Processing pipeline with RAG & validation...'}
            </p>
          </div>
        </div>

        {/* Progress Bar & Percentage */}
        <div className="my-5 space-y-2">
          <div className="flex justify-between text-xs text-slate-400 font-mono">
            <span className="truncate max-w-[280px]">{displayMessage}</span>
            <span className="font-bold text-brand-400">{Math.round(displayProgress)}%</span>
          </div>
          <div className="w-full bg-slate-950 rounded-full h-3 overflow-hidden p-0.5 border border-slate-800">
            <div
              className={`h-full rounded-full transition-all duration-300 ${
                isCompleted
                  ? 'bg-emerald-500'
                  : isFailed
                  ? 'bg-red-500'
                  : 'bg-gradient-to-r from-brand-500 via-indigo-500 to-emerald-400'
              }`}
              style={{ width: `${displayProgress}%` }}
            />
          </div>
        </div>

        {/* Status Messages */}
        {isFailed && (
          <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-3 mb-4 text-xs text-red-300">
            <strong>Error:</strong> {error || task?.error || 'Execution failed. Please try again.'}
          </div>
        )}

        {isCompleted && (
          <div className="bg-emerald-500/10 border border-emerald-500/20 rounded-xl p-3 mb-4 text-xs text-emerald-300 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>Success! Data refreshed.</span>
          </div>
        )}

        {/* Actions */}
        <div className="flex justify-end gap-2 mt-4">
          {(isCompleted || isFailed) && (
            <button
              onClick={onClose}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-750 text-slate-200 text-xs font-semibold rounded-xl transition"
            >
              Close
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
