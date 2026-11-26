import React, { useState, useEffect } from 'react';
import { Sparkles, GitBranch, Download, Loader2, Edit3, X, Check, RotateCw } from 'lucide-react';
import api from '../../services/api';
import { downloadDocument } from '../../utils/exportHelper';
import { TaskProgressModal } from '../common/TaskProgressModal';
import { GenerateWithModelButton } from '../common/GenerateWithModelButton';
import { ModelPickerPopup } from '../common/ModelSelector';

const STRENGTH_LABELS = ['—', 'Low', 'Medium', 'High'];

export const COLOMappingTab = ({ subject, aiModel, onModelChange }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [taskId, setTaskId] = useState(null);
  const [downloading, setDownloading] = useState(false);
  const [editingCO, setEditingCO] = useState(null); // CO code currently editing
  const [editStrengths, setEditStrengths] = useState({}); // loCode -> strength
  const [showRegenModelPopup, setShowRegenModelPopup] = useState(false);

  const selectedModel = aiModel || localStorage.getItem('adapt_ai_model') || 'groq';

  const fetchMatrix = async () => {
    try {
      const res = await api.get(`/subjects/${subject.id}/co-lo-mappings`);
      setData(res.data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMatrix();
  }, [subject.id]);

  const handleGenerate = async (model, regenerate = false) => {
    const useModel = model || selectedModel;
    setTaskId('starting');
    try {
      const res = await api.post(`/subjects/${subject.id}/co-lo-mappings/generate`, {
        regenerate,
        ai_model: useModel,
      });
      setTaskId(res.data.task_id);
    } catch (e) {
      setTaskId(null);
      console.error(e);
      alert(e.response?.data?.detail || 'Failed to start generation');
    }
  };

  const openEditModal = (coCode) => {
    setEditingCO(coCode);
    const strengths = {};
    if (data?.lo_list) {
      data.lo_list.forEach((lo) => {
        const cell = data.matrix?.[lo]?.[coCode];
        strengths[lo] = cell?.strength || 0;
      });
    }
    setEditStrengths(strengths);
  };

  const saveCOEdits = async () => {
    if (!editingCO || !data) return;
    try {
      for (const lo of data.lo_list || []) {
        const cell = data.matrix?.[lo]?.[editingCO];
        const currentStrength = cell?.strength || 0;
        const newStrength = editStrengths[lo] ?? 0;
        if (cell?.id && currentStrength !== newStrength) {
          await api.put(`/co-lo-mappings/${cell.id}`, { mapping_strength: newStrength });
        }
      }
      setEditingCO(null);
      await fetchMatrix();
    } catch (e) {
      console.error(e);
      alert('Failed to save mapping changes');
    }
  };

  if (loading) {
    return <div className="text-center py-12 text-slate-500">Loading CO-LO mapping...</div>;
  }

  const coRows = data?.co_rows || [];

  return (
    <div className="space-y-6">
      {/* Action Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <GitBranch className="w-5 h-5 text-brand-400" /> CO-LO Mapping Matrix
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Course Outcome statements mapped to Learning Outcome identifiers (Screenshot 1 format)
          </p>
        </div>
        <div className="flex items-center gap-2">
          {coRows.length > 0 && (
            <button
              onClick={async () => {
                setDownloading(true);
                try {
                  await downloadDocument({ sourceId: subject.id, sourceType: 'OBE_MATRIX' });
                } catch (e) {
                  alert(e.message);
                } finally {
                  setDownloading(false);
                }
              }}
              disabled={downloading}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-750 text-brand-400 text-xs font-semibold rounded-xl border border-slate-700 flex items-center gap-2 transition disabled:opacity-50"
            >
              {downloading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
              Export DOCX
            </button>
          )}

          <GenerateWithModelButton
            onGenerate={(model) => handleGenerate(model, false)}
            currentModel={selectedModel}
            onModelChange={onModelChange}
            disabled={!!taskId}
            label={taskId ? 'Generating...' : 'AI Suggest'}
          />

          <button
            onClick={() => {
              if (confirm('Regenerate draft CO-LO mappings? Faculty-approved mappings will be preserved.')) {
                setShowRegenModelPopup(true);
              }
            }}
            disabled={!!taskId}
            title="Explicitly regenerate draft mappings while preserving approved records"
            className="px-3 py-2 bg-slate-800 hover:bg-slate-750 text-slate-300 text-xs font-semibold rounded-xl border border-slate-700 flex items-center gap-1.5 disabled:opacity-50 transition"
          >
            {taskId ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RotateCw className="w-3.5 h-3.5" />}
            <span>Force Regenerate</span>
          </button>
        </div>
      </div>

      {/* Main Table following Screenshot 1 */}
      {coRows.length > 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl shadow-xl overflow-hidden">
          {/* Institutional Section Banner */}
          <div className="bg-slate-950 px-6 py-3.5 border-b border-slate-800 flex items-center gap-3">
            <span className="bg-black text-white text-xs font-bold px-2 py-1 rounded">1.c</span>
            <span className="text-sm font-bold text-white tracking-wide">
              Course Outcome (CO) Statements mapping with Learning Outcome (LO)
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-slate-950/60 border-b border-slate-800 text-slate-300">
                  <th className="w-24 px-6 py-3.5 font-bold text-xs uppercase tracking-wider border-r border-slate-800">
                    {/* Blank top-left header following Screenshot 1 */}
                  </th>
                  <th className="px-6 py-3.5 font-bold text-xs uppercase tracking-wider text-slate-200">
                    Mapped to Learning Outcomes
                  </th>
                  <th className="w-24 px-4 py-3.5 font-bold text-xs text-right text-slate-400">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {coRows.map((row) => (
                  <tr key={row.co_code} className="hover:bg-slate-850/50 transition">
                    <td className="px-6 py-4 font-mono font-bold text-sm text-brand-400 border-r border-slate-800 bg-slate-950/20 whitespace-nowrap">
                      {row.co_code}
                    </td>
                    <td className="px-6 py-4">
                      {row.mapped_los_string ? (
                        <div className="flex flex-wrap items-center gap-2">
                          {row.mapped_los.map((loIdentifier) => (
                            <span
                              key={loIdentifier}
                              className="font-mono text-xs font-semibold px-2 py-0.5 rounded-md bg-slate-800 text-slate-200 border border-slate-700"
                            >
                              {loIdentifier}
                            </span>
                          ))}
                          <span className="text-xs text-slate-400 ml-2 hidden sm:inline">
                            ({row.mapped_los.length} mapped LOs)
                          </span>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-500 italic">None mapped</span>
                      )}
                    </td>
                    <td className="px-4 py-4 text-right">
                      <button
                        onClick={() => openEditModal(row.co_code)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium rounded-lg bg-slate-800 hover:bg-slate-750 text-slate-300 hover:text-white border border-slate-700 transition"
                      >
                        <Edit3 className="w-3 h-3 text-brand-400" /> Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="text-center py-16 text-slate-500 bg-slate-900 border border-slate-800 rounded-2xl">
          <GitBranch className="w-10 h-10 mx-auto mb-3 opacity-30 text-brand-400" />
          <p className="font-semibold text-white">No CO-LO mapping data</p>
          <p className="text-xs mt-1">Generate COs and LOs first, then create mappings.</p>
        </div>
      )}

      {/* Modal for Editing LO Mappings for a Specific CO */}
      {editingCO && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 w-full max-w-2xl shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-800">
              <div>
                <h3 className="text-base font-bold text-white flex items-center gap-2">
                  <Edit3 className="w-4 h-4 text-brand-400" /> Manage LO Mappings for {editingCO}
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">Toggle alignment strength (0=None, 1=Low, 2=Med, 3=High)</p>
              </div>
              <button
                onClick={() => setEditingCO(null)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="max-h-[380px] overflow-y-auto space-y-2 pr-1">
              {(data?.lo_list || []).map((lo) => {
                const strength = editStrengths[lo] ?? 0;
                return (
                  <div
                    key={lo}
                    className="flex items-center justify-between p-3 rounded-xl bg-slate-850/60 border border-slate-800 hover:border-slate-700 transition"
                  >
                    <span className="font-mono text-xs font-bold text-white">{lo}</span>
                    <div className="flex items-center gap-1.5">
                      {[0, 1, 2, 3].map((lvl) => (
                        <button
                          key={lvl}
                          type="button"
                          onClick={() => setEditStrengths((prev) => ({ ...prev, [lo]: lvl }))}
                          className={`px-2.5 py-1 rounded-lg text-xs font-mono font-semibold transition ${
                            strength === lvl
                              ? lvl === 0
                                ? 'bg-slate-700 text-slate-300'
                                : 'bg-brand-500 text-white shadow-md'
                              : 'bg-slate-800 text-slate-500 hover:text-slate-300'
                          }`}
                        >
                          {lvl === 0 ? 'Off' : `${lvl}: ${STRENGTH_LABELS[lvl]}`}
                        </button>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
              <button
                type="button"
                onClick={() => setEditingCO(null)}
                className="px-4 py-2 text-xs font-semibold rounded-xl bg-slate-800 hover:bg-slate-750 text-slate-300 transition"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={saveCOEdits}
                className="px-5 py-2 text-xs font-semibold rounded-xl bg-brand-500 hover:bg-brand-600 text-white transition shadow-lg shadow-brand-500/20 flex items-center gap-1.5"
              >
                <Check className="w-3.5 h-3.5" /> Save Mappings
              </button>
            </div>
          </div>
        </div>
      )}
      {showRegenModelPopup && (
        <ModelPickerPopup
          currentModel={selectedModel}
          onSelect={(model) => {
            if (onModelChange) onModelChange(model);
            setShowRegenModelPopup(false);
            handleGenerate(model, true);
          }}
          onClose={() => setShowRegenModelPopup(false)}
        />
      )}
      <TaskProgressModal
        taskId={taskId}
        title="Generating CO-LO Mappings"
        onComplete={() => {
          setTaskId(null);
          fetchMatrix();
        }}
        onClose={() => setTaskId(null)}
      />
    </div>
  );
};
