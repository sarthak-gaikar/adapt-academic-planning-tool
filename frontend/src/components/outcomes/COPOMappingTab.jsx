import React, { useState, useEffect } from 'react';
import { Sparkles, CheckCheck, Download, Loader2, RotateCw, Table as TableIcon, Info, Edit3, X, Check } from 'lucide-react';
import api from '../../services/api';
import { TaskProgressModal } from '../common/TaskProgressModal';
import { downloadDocument } from '../../utils/exportHelper';
import { GenerateWithModelButton } from '../common/GenerateWithModelButton';
import { ModelPickerPopup } from '../common/ModelSelector';

export const COPOMappingTab = ({ subject, aiModel, onModelChange }) => {
  const [matrixData, setMatrixData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [taskId, setTaskId] = useState(null);
  const [downloading, setDownloading] = useState(false);
  const [editingCell, setEditingCell] = useState(null); // { id, coCode, poCode, currentLevel, formatted }
  const [editLevel, setEditLevel] = useState(0);
  const [showRecalcModelPopup, setShowRecalcModelPopup] = useState(false);

  const selectedModel = aiModel || localStorage.getItem('adapt_ai_model') || 'groq';

  const fetchMatrix = async () => {
    try {
      const res = await api.get(`/subjects/${subject.id}/co-po`);
      setMatrixData(res.data);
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
      const res = await api.post(`/subjects/${subject.id}/co-po/generate`, {
        regenerate,
        ai_model: useModel,
      });
      setTaskId(res.data.task_id);
    } catch (err) {
      setTaskId(null);
      alert(err.response?.data?.detail || 'Failed to start generation');
    }
  };

  const handleSaveCellLevel = async () => {
    if (!editingCell?.id) return;
    try {
      await api.put(`/co-po/${editingCell.id}`, { approved_level: parseInt(editLevel) });
      setEditingCell(null);
      fetchMatrix();
    } catch (err) {
      alert('Failed to update mapping cell');
    }
  };

  const handleApproveAll = async () => {
    try {
      await api.post(`/subjects/${subject.id}/co-po/approve`);
      fetchMatrix();
    } catch (err) {
      alert('Failed to approve matrix');
    }
  };

  const getCellBg = (formatted) => {
    if (!formatted || formatted === '-') {
      return 'bg-slate-950/40 text-slate-500 font-medium';
    }
    return 'bg-brand-500/10 text-brand-300 font-bold border border-brand-500/30 hover:bg-brand-500/20';
  };

  return (
    <div className="space-y-6">
      {/* Action Header */}
      <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 flex flex-col sm:flex-row items-center justify-between gap-4 shadow-xl">
        <div>
          <span className="text-xs font-mono font-semibold px-2.5 py-1 rounded-md bg-brand-500/10 text-brand-400 border border-brand-500/20 uppercase tracking-wider">
            Institutional Accreditation Matrix
          </span>
          <h2 className="text-xl font-bold text-white mt-2">1.d Mapping of COs with POs</h2>
          <p className="text-xs text-slate-400 mt-1 max-w-xl">
            Derived deterministically via the CO → LO → PI → PO chain with institutional count normalization (Screenshot 2 layout).
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {matrixData && Object.keys(matrixData.matrix || {}).length > 0 && (
            <>
              <button
                onClick={async () => {
                  setDownloading(true);
                  try {
                    await downloadDocument({ sourceId: subject.id, sourceType: 'PO_PI' });
                  } catch (e) {
                    alert(e.message);
                  } finally {
                    setDownloading(false);
                  }
                }}
                disabled={downloading}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-750 text-brand-400 border border-slate-700 text-xs font-semibold transition disabled:opacity-50"
              >
                {downloading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
                Export DOCX
              </button>

              <button
                onClick={handleApproveAll}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-750 text-emerald-400 border border-slate-700 text-xs font-semibold transition"
              >
                <CheckCheck className="w-4 h-4" /> Approve Matrix
              </button>
            </>
          )}

          <GenerateWithModelButton
            onGenerate={(model) => handleGenerate(model, true)}
            currentModel={selectedModel}
            onModelChange={onModelChange}
            disabled={!!taskId}
            label={taskId ? 'Deriving Matrix...' : 'Derive Matrix'}
          />

          <button
            onClick={() => {
              if (confirm('Recalculate CO-PO matrix from current LO-PI mappings? Approved cells will be preserved.')) {
                setShowRecalcModelPopup(true);
              }
            }}
            disabled={!!taskId}
            title="Recalculate derivation from current CO-LO and LO-PI mappings while preserving approved cells"
            className="inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-750 text-slate-300 border border-slate-700 text-xs font-semibold transition disabled:opacity-50"
          >
            {taskId ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RotateCw className="w-3.5 h-3.5" />} Force Recalculate
          </button>
        </div>
      </div>

      {/* Institutional Method Information Callout */}
      {matrixData && matrixData.total_contributions > 0 && (
        <div className="bg-slate-900/60 border border-slate-800 rounded-2xl px-5 py-3 flex items-center justify-between text-xs text-slate-400">
          <div className="flex items-center gap-2">
            <Info className="w-4 h-4 text-brand-400 flex-shrink-0" />
            <span>
              Total course PI contributions: <strong className="text-white font-mono">{matrixData.total_contributions}</strong>.
              Normalized cell values represent <span className="font-mono text-slate-200">contributions / {matrixData.total_contributions}</span>.
            </span>
          </div>
        </div>
      )}

      {/* Matrix Table — EXACT LAYOUT FROM SCREENSHOT 2 */}
      {loading ? (
        <div className="text-center py-12 text-slate-500">Loading correlation matrix...</div>
      ) : !matrixData || Object.keys(matrixData.matrix || {}).length === 0 ? (
        <div className="bg-slate-900 border border-dashed border-slate-800 rounded-3xl p-12 text-center">
          <TableIcon className="w-10 h-10 mx-auto mb-3 opacity-30 text-brand-400" />
          <h3 className="text-base font-semibold text-white">No CO-PO Matrix Derived Yet</h3>
          <p className="text-xs text-slate-400 max-w-sm mx-auto mt-1 mb-5">
            Derives mappings automatically through the CO → LO → PI → PO chain. Ensure CO-LO and LO-PI mappings are created first.
          </p>
          <GenerateWithModelButton
            onGenerate={(model) => handleGenerate(model, true)}
            currentModel={selectedModel}
            onModelChange={onModelChange}
            disabled={false}
            label="Derive Now"
          />
        </div>
      ) : (
        <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 shadow-xl overflow-x-auto">
          <table className="w-full text-center border-collapse border border-slate-800">
            <thead>
              {/* Header Row 1: PO Codes (PO 1, PO 2, ... PO 12) */}
              <tr className="bg-slate-950/80">
                <th
                  rowSpan={2}
                  className="w-24 p-3 text-center text-xs font-mono font-bold text-slate-400 border border-slate-800 bg-slate-950/90"
                >
                  {/* Blank top-left header following Screenshot 2 */}
                </th>
                {matrixData.po_headers?.map((poH) => (
                  <th
                    key={poH.po_code}
                    className="p-3 text-xs font-mono font-bold text-white border border-slate-800 min-w-[70px]"
                  >
                    {poH.po_code.replace('PO', 'PO ')}
                  </th>
                ))}
              </tr>

              {/* Header Row 2: Sub-headings (Knowledge A, Analysis, Design, ...) */}
              <tr className="bg-slate-950/50">
                {matrixData.po_headers?.map((poH) => (
                  <th
                    key={poH.po_code}
                    className="p-2 text-[10px] font-medium text-slate-400 border border-slate-800 leading-tight min-w-[70px]"
                  >
                    {poH.label}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {matrixData.co_list?.map((co) => (
                <tr key={co} className="hover:bg-slate-850/40 transition">
                  {/* Row Label (CO 1, CO 2, ...) */}
                  <td className="p-3 text-center font-mono font-bold text-brand-400 text-xs border border-slate-800 bg-slate-950/40 whitespace-nowrap">
                    {co.replace('CO', 'CO ')}
                  </td>

                  {/* Matrix Cells */}
                  {matrixData.po_headers?.map((poH) => {
                    const po = poH.po_code;
                    const cell = matrixData.matrix[co]?.[po];
                    const formatted = cell?.formatted || '-';
                    const rationale = cell?.rationale || '';

                    return (
                      <td
                        key={po}
                        onClick={() => {
                          if (cell?.id) {
                            setEditingCell({
                              id: cell.id,
                              coCode: co,
                              poCode: po,
                              formatted,
                              currentLevel: cell.approved ?? cell.suggested ?? 0,
                            });
                            setEditLevel(cell.approved ?? cell.suggested ?? 0);
                          }
                        }}
                        className={`p-3 text-xs font-mono border border-slate-800 cursor-pointer transition select-none ${getCellBg(
                          formatted
                        )}`}
                        title={rationale ? `${rationale} (Click to edit)` : 'No direct alignment'}
                      >
                        {formatted}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>

          {/* Table Legend */}
          <div className="flex flex-wrap items-center justify-between gap-4 mt-6 pt-4 border-t border-slate-800 text-xs text-slate-400 font-mono">
            <div className="flex items-center gap-4">
              <span className="flex items-center gap-1.5">
                <span className="w-3.5 h-3.5 rounded bg-slate-950 border border-slate-800"></span>
                <span>—: No alignment</span>
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-3.5 h-3.5 rounded bg-brand-500/20 border border-brand-500/40"></span>
                <span>X/{matrixData.total_contributions}: Mapped contributions</span>
              </span>
            </div>
            <span>Click any cell to inspect justification or customize level.</span>
          </div>
        </div>
      )}

      {/* Cell Edit Modal */}
      {editingCell && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 w-full max-w-md shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-800">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Edit3 className="w-4 h-4 text-brand-400" />
                Edit Cell: {editingCell.coCode} → {editingCell.poCode}
              </h3>
              <button
                onClick={() => setEditingCell(null)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-3">
              <div className="bg-slate-850 p-3 rounded-xl border border-slate-800 text-xs text-slate-300">
                <p>
                  Institutional Value: <strong className="font-mono text-brand-400">{editingCell.formatted}</strong>
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-400 mb-1.5">
                  Faculty Correlation Level (0-3)
                </label>
                <select
                  value={editLevel}
                  onChange={(e) => setEditLevel(parseInt(e.target.value))}
                  className="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:ring-1 focus:ring-brand-400"
                >
                  <option value="0">0: None</option>
                  <option value="1">1: Low</option>
                  <option value="2">2: Medium</option>
                  <option value="3">3: High</option>
                </select>
              </div>
            </div>

            <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
              <button
                type="button"
                onClick={() => setEditingCell(null)}
                className="px-4 py-2 text-xs font-semibold rounded-xl bg-slate-800 hover:bg-slate-750 text-slate-300 transition"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSaveCellLevel}
                className="px-5 py-2 text-xs font-semibold rounded-xl bg-brand-500 hover:bg-brand-600 text-white transition flex items-center gap-1.5 shadow-lg shadow-brand-500/20"
              >
                <Check className="w-3.5 h-3.5" /> Save Level
              </button>
            </div>
          </div>
        </div>
      )}

      {showRecalcModelPopup && (
        <ModelPickerPopup
          currentModel={selectedModel}
          onSelect={(model) => {
            if (onModelChange) onModelChange(model);
            setShowRecalcModelPopup(false);
            handleGenerate(model, true);
          }}
          onClose={() => setShowRecalcModelPopup(false)}
        />
      )}

      <TaskProgressModal
        taskId={taskId}
        title="Deriving Institutional CO-PO Correlations"
        onComplete={() => {
          setTaskId(null);
          fetchMatrix();
        }}
        onClose={() => setTaskId(null)}
      />
    </div>
  );
};
