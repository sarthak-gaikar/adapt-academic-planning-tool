import React, { useState, useEffect } from 'react';
import { Sparkles, Network, Download, Loader2, Search, Filter, BookOpen, RotateCw } from 'lucide-react';
import api from '../../services/api';
import { downloadDocument } from '../../utils/exportHelper';
import { TaskProgressModal } from '../common/TaskProgressModal';
import { GenerateWithModelButton } from '../common/GenerateWithModelButton';
import { ModelPickerPopup } from '../common/ModelSelector';

const LEVEL_LABELS = ['—', 'Low', 'Medium', 'High'];
const LEVEL_COLORS = [
  'bg-slate-800 text-slate-500',
  'bg-amber-500/10 text-amber-400 border border-amber-500/20',
  'bg-blue-500/10 text-blue-400 border border-blue-500/20',
  'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20',
];

const BLOOM_COLORS = {
  Remembering: 'bg-slate-800 text-slate-300 border-slate-700',
  Understanding: 'bg-blue-500/10 text-blue-400 border-blue-500/20',
  Applying: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20',
  Analyzing: 'bg-amber-500/10 text-amber-400 border-amber-500/20',
  Evaluating: 'bg-purple-500/10 text-purple-400 border-purple-500/20',
  Creating: 'bg-rose-500/10 text-rose-400 border-rose-500/20',
};

export const LOPIMappingTab = ({ subject, aiModel, onModelChange }) => {
  const [matrix, setMatrix] = useState(null);
  const [loading, setLoading] = useState(true);
  const [taskId, setTaskId] = useState(null);
  const [downloading, setDownloading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedPOFilter, setSelectedPOFilter] = useState('ALL');
  const [showRegenModelPopup, setShowRegenModelPopup] = useState(false);

  const selectedModel = aiModel || localStorage.getItem('adapt_ai_model') || 'groq';

  const fetchMatrix = async () => {
    try {
      const res = await api.get(`/subjects/${subject.id}/lo-pi-mappings`);
      setMatrix(res.data);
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
      const res = await api.post(`/subjects/${subject.id}/lo-pi-mappings/generate`, {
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

  const handleCellClick = async (loCode, piCode, cell) => {
    if (!cell?.id) return;
    const newLevel = ((cell.level || 0) + 1) % 4;
    try {
      await api.put(`/lo-pi-mappings/${cell.id}`, { mapping_level: newLevel });
      fetchMatrix();
    } catch (e) {
      console.error(e);
    }
  };

  if (loading) {
    return <div className="text-center py-12 text-slate-500">Loading LO-PI mapping...</div>;
  }

  // Group PIs by PO prefix for header rendering
  const pisByPO = {};
  if (matrix?.pi_list) {
    matrix.pi_list.forEach((pi) => {
      const poNum = pi.split('.')[0].replace('PI', '').trim();
      const po = `PO${poNum}`;
      if (!pisByPO[po]) pisByPO[po] = [];
      pisByPO[po].push(pi);
    });
  }

  // Filter PI details for the readable section above the table
  const allPIDetails = matrix?.pi_details || [];
  const filteredPIDetails = allPIDetails.filter((pi) => {
    const matchesSearch =
      pi.pi_code.toLowerCase().includes(searchTerm.toLowerCase()) ||
      pi.statement.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (pi.bloom_level && pi.bloom_level.toLowerCase().includes(searchTerm.toLowerCase()));
    const matchesPO =
      selectedPOFilter === 'ALL' ||
      pi.po_code?.toUpperCase().replace(' ', '') === selectedPOFilter.toUpperCase();
    return matchesSearch && matchesPO;
  });

  // Extract unique PO codes for filter pills
  const availablePOs = ['ALL', ...Array.from(new Set(allPIDetails.map((p) => p.po_code).filter(Boolean)))];

  return (
    <div className="space-y-6">
      {/* Action Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <Network className="w-5 h-5 text-brand-400" /> LO-PI Mapping Matrix
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Maps Learning Outcomes to Performance Indicators to establish the LO→PI→PO traceability chain
          </p>
        </div>
        <div className="flex items-center gap-2">
          {matrix && matrix.lo_list?.length > 0 && (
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
              if (confirm('Regenerate draft LO-PI mappings? Faculty-approved mappings will be preserved.')) {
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

      {/* SECTION REQUIRED BY ITEM 3: Readable Section Above the Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 pb-3 border-b border-slate-800">
          <div>
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-brand-400" />
              Approved Performance Indicators (Institutional Knowledge Base)
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Authoritative indicators from institutional PO-PI guidelines with IDs, Bloom’s taxonomy levels, and descriptions
            </p>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {/* Search Box */}
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                placeholder="Search PIs or Bloom levels..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-8 pr-3 py-1.5 bg-slate-800 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-brand-400 w-48 sm:w-56"
              />
            </div>
          </div>
        </div>

        {/* PO Filter Pills */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 no-scrollbar text-xs">
          <span className="text-slate-500 text-[11px] font-semibold flex items-center gap-1 mr-1">
            <Filter className="w-3 h-3" /> Filter PO:
          </span>
          {availablePOs.map((po) => (
            <button
              key={po}
              onClick={() => setSelectedPOFilter(po)}
              className={`px-2.5 py-1 rounded-lg text-[11px] font-mono font-semibold transition whitespace-nowrap ${
                selectedPOFilter === po
                  ? 'bg-brand-500 text-white shadow-md'
                  : 'bg-slate-800 text-slate-400 hover:text-white border border-slate-700/60'
              }`}
            >
              {po}
            </button>
          ))}
        </div>

        {/* PI Cards / List */}
        {filteredPIDetails.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 max-h-[360px] overflow-y-auto pr-1">
            {filteredPIDetails.map((pi) => {
              const bloomClass =
                BLOOM_COLORS[pi.bloom_level] || 'bg-slate-800 text-slate-300 border-slate-700';
              return (
                <div
                  key={pi.id || pi.pi_code}
                  className="bg-slate-850/80 border border-slate-800 hover:border-slate-700 rounded-xl p-3.5 transition flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-brand-400 bg-brand-500/10 px-2 py-0.5 rounded border border-brand-500/20">
                          {pi.pi_code.startsWith('PI') ? pi.pi_code : `PI ${pi.pi_code}`}
                        </span>
                        {pi.po_code && (
                          <span className="font-mono text-[10px] text-slate-400 bg-slate-800 px-1.5 py-0.5 rounded border border-slate-700">
                            {pi.po_code}
                          </span>
                        )}
                      </div>
                      {pi.bloom_level && (
                        <span className={`text-[10px] font-semibold px-2 py-0.5 rounded border ${bloomClass}`}>
                          {pi.bloom_level}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-300 leading-relaxed line-clamp-3" title={pi.statement}>
                      {pi.statement}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="text-xs text-slate-500 italic py-2">No Performance Indicators match the search filter.</p>
        )}
      </div>

      {/* LO-PI Mapping Table */}
      {matrix && matrix.lo_list?.length > 0 && matrix.pi_list?.length > 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-white">LO–PI Correlation Table</h3>
            <span className="text-xs text-slate-400">Click cell to cycle level (0→1→2→3→0)</span>
          </div>

          <div className="overflow-x-auto max-h-[600px] overflow-y-auto">
            <table className="w-full text-xs border-collapse">
              <thead className="sticky top-0 z-20">
                {/* PO group header */}
                <tr className="bg-slate-900">
                  <th className="sticky left-0 z-30 bg-slate-900 px-3 py-1 border-b border-slate-700"></th>
                  {Object.entries(pisByPO).map(([po, pis]) => (
                    <th
                      key={po}
                      colSpan={pis.length}
                      className="px-2 py-1.5 text-center text-[10px] font-bold text-slate-300 border-b border-slate-700 bg-slate-800/50"
                    >
                      {po}
                    </th>
                  ))}
                </tr>
                {/* PI code header */}
                <tr className="bg-slate-900">
                  <th className="sticky left-0 z-30 bg-slate-900 px-3 py-2 text-left text-slate-400 font-semibold border-b border-slate-700">
                    LO \ PI
                  </th>
                  {matrix.pi_list.map((pi) => (
                    <th
                      key={pi}
                      className="px-1 py-2 text-center text-[10px] text-slate-400 font-mono border-b border-slate-700 min-w-[45px]"
                      style={{ writingMode: 'vertical-lr', textOrientation: 'mixed' }}
                    >
                      {pi}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {matrix.lo_list.map((lo) => (
                  <tr key={lo} className="hover:bg-slate-850/50 transition">
                    <td className="sticky left-0 z-10 bg-slate-900 px-3 py-1.5 font-mono font-bold text-brand-400 text-[10px] border-b border-slate-800 whitespace-nowrap">
                      {lo}
                    </td>
                    {matrix.pi_list.map((pi) => {
                      const cell = matrix.matrix?.[lo]?.[pi];
                      const level = cell?.level || 0;
                      return (
                        <td key={pi} className="px-0.5 py-0.5 text-center border-b border-slate-800">
                          <button
                            onClick={() => handleCellClick(lo, pi, cell)}
                            className={`w-full px-1 py-1 rounded text-[9px] font-bold cursor-pointer transition ${LEVEL_COLORS[level]}`}
                            title={cell?.rationale || `Level: ${level}`}
                          >
                            {level > 0 ? level : ''}
                          </button>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Legend */}
          <div className="flex items-center gap-4 text-[10px] text-slate-500 pt-2 border-t border-slate-800">
            <span className="font-semibold text-slate-400">Level Legend:</span>
            {LEVEL_LABELS.map((label, i) => (
              <span key={i} className={`px-2 py-0.5 rounded font-mono ${LEVEL_COLORS[i]}`}>
                {i}: {label}
              </span>
            ))}
          </div>
        </div>
      ) : (
        <div className="text-center py-16 text-slate-500 bg-slate-900 border border-slate-800 rounded-2xl">
          <Network className="w-10 h-10 mx-auto mb-3 opacity-30 text-brand-400" />
          <p className="font-semibold text-white">No LO-PI mapping data</p>
          <p className="text-xs mt-1">Generate LOs and ensure institutional PIs are synced, then create mappings.</p>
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
        title="Generating LO-PI Mappings"
        onComplete={() => {
          setTaskId(null);
          fetchMatrix();
        }}
        onClose={() => setTaskId(null)}
      />
    </div>
  );
};
