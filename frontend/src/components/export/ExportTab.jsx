import React, { useState, useEffect } from 'react';
import {
  Download,
  FileText,
  CheckCircle2,
  FileCheck2,
  Calendar,
  KeyRound,
  Sparkles,
  BookOpen,
  Layers,
  GraduationCap,
  Table,
  Network,
  HelpCircle,
  FileArchive,
  Check,
  Loader2,
  AlertCircle,
  FolderDown,
} from 'lucide-react';
import api from '../../services/api';
import { downloadDocument } from '../../utils/exportHelper';

export const ExportTab = ({ subject }) => {
  const [inventory, setInventory] = useState(null);
  const [loading, setLoading] = useState(true);
  const [downloadingKey, setDownloadingKey] = useState(null);
  const [downloadSuccessKey, setDownloadSuccessKey] = useState(null);
  const [errorMsg, setErrorMsg] = useState(null);

  const fetchInventory = async () => {
    try {
      setLoading(true);
      const res = await api.get(`/subjects/${subject.id}/export-inventory`);
      setInventory(res.data.items);
    } catch (e) {
      console.error('Failed to load export inventory:', e);
      setErrorMsg('Failed to load document inventory.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchInventory();
  }, [subject.id]);

  const handleDownload = async (key, sourceId, sourceType, extra = {}) => {
    setDownloadingKey(key);
    setErrorMsg(null);
    try {
      await downloadDocument({
        sourceId: sourceId || subject.id,
        sourceType,
        format: 'DOCX',
        ...extra,
      });
      setDownloadSuccessKey(key);
      setTimeout(() => setDownloadSuccessKey(null), 3000);
    } catch (err) {
      setErrorMsg(`Failed to export ${sourceType}: ${err.message}`);
    } finally {
      setDownloadingKey(null);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-slate-400 space-y-3">
        <Loader2 className="w-8 h-8 animate-spin text-brand-500" />
        <p className="text-sm">Preparing university export inventory...</p>
      </div>
    );
  }

  const items = inventory || {};

  return (
    <div className="space-y-8 max-w-5xl mx-auto pb-12">
      {/* Top Banner */}
      <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 sm:p-8 shadow-2xl relative overflow-hidden">
        <div className="absolute right-0 top-0 w-96 h-96 bg-brand-500/5 rounded-full blur-3xl pointer-events-none" />
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono font-semibold px-2.5 py-1 rounded-md bg-brand-500/10 text-brand-400 border border-brand-500/20 uppercase tracking-wider">
                University Document Publishing Hub
              </span>
              <span className="text-xs font-mono font-semibold px-2.5 py-1 rounded-md bg-purple-500/10 text-purple-400 border border-purple-500/20">
                NBA / NAAC Ready
              </span>
            </div>
            <h2 className="text-2xl font-bold text-white mt-2.5 tracking-tight">
              Export Faculty-Ready Course Documentation
            </h2>
            <p className="text-xs text-slate-400 mt-1.5 max-w-2xl leading-relaxed">
              Generate officially formatted Microsoft Word (.docx) documents complete with institutional headers,
              modular tables, Bloom cognitive tags, and Outcome-Based Education articulation matrices.
            </p>
          </div>

          {/* Master One-Click Export Button */}
          <div className="shrink-0">
            <button
              onClick={() => handleDownload('master_dossier', subject.id, 'COURSE_DOSSIER')}
              disabled={downloadingKey === 'master_dossier'}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2.5 px-6 py-3.5 bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 text-white font-bold text-xs rounded-2xl shadow-xl shadow-brand-500/25 transition-all transform active:scale-95 disabled:opacity-50"
            >
              {downloadingKey === 'master_dossier' ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" /> Compiling Dossier...
                </>
              ) : downloadSuccessKey === 'master_dossier' ? (
                <>
                  <Check className="w-4 h-4 text-emerald-300" /> Dossier Downloaded!
                </>
              ) : (
                <>
                  <FolderDown className="w-4 h-4" /> Download Complete Course File (All-in-One)
                </>
              )}
            </button>
          </div>
        </div>

        {errorMsg && (
          <div className="mt-4 p-3 bg-rose-500/10 border border-rose-500/30 rounded-xl text-xs text-rose-300 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{errorMsg}</span>
          </div>
        )}
      </div>

      {/* Grid of Course Document Modules */}
      <div className="space-y-8">
        {/* Section 1: Curriculum & Syllabus */}
        <div>
          <div className="flex items-center gap-2 mb-3 px-1">
            <BookOpen className="w-4 h-4 text-brand-400" />
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">
              1. Curriculum & Modular Syllabus
            </h3>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Syllabus Card */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex flex-col justify-between shadow-lg hover:border-slate-700 transition">
              <div className="flex items-start gap-4">
                <div className="p-3 rounded-xl bg-blue-500/10 text-blue-400 shrink-0">
                  <BookOpen className="w-6 h-6" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h4 className="font-bold text-white text-sm">Course Syllabus & Modular Specification</h4>
                    {items.syllabus?.count > 0 && (
                      <span className="px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-400 font-mono text-[10px] font-bold">
                        {items.syllabus.count} Units
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-400 mt-1">
                    Complete syllabus with unit-wise contact hours, detailed topics, and recommended textbooks.
                  </p>
                </div>
              </div>

              <div className="mt-5 pt-4 border-t border-slate-800/80 flex items-center justify-between">
                <span className="text-[11px] font-mono text-slate-400">Format: .DOCX</span>
                <button
                  onClick={() => handleDownload('syllabus', items.syllabus?.source_id, 'SYLLABUS')}
                  disabled={!items.syllabus?.available || downloadingKey === 'syllabus'}
                  className="inline-flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition disabled:opacity-40"
                >
                  {downloadingKey === 'syllabus' ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : downloadSuccessKey === 'syllabus' ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Download className="w-3.5 h-3.5 text-brand-400" />
                  )}
                  Export Syllabus
                </button>
              </div>
            </div>

            {/* AAP Card */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex flex-col justify-between shadow-lg hover:border-slate-700 transition">
              <div className="flex items-start gap-4">
                <div className="p-3 rounded-xl bg-purple-500/10 text-purple-400 shrink-0">
                  <Calendar className="w-6 h-6" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h4 className="font-bold text-white text-sm">Academic Activity Plan (AAP)</h4>
                    {items.aap?.available && (
                      <span className="px-2 py-0.5 rounded-full bg-purple-500/10 text-purple-400 font-mono text-[10px] font-bold">
                        15 Weeks
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-400 mt-1">
                    Landscape tabular curriculum roadmap matching teaching hours, methods, and CO mappings.
                  </p>
                </div>
              </div>

              <div className="mt-5 pt-4 border-t border-slate-800/80 flex items-center justify-between">
                <span className="text-[11px] font-mono text-slate-400">Format: .DOCX (Landscape)</span>
                <button
                  onClick={() => handleDownload('aap', items.aap?.source_id, 'AAP')}
                  disabled={!items.aap?.available || downloadingKey === 'aap'}
                  className="inline-flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition disabled:opacity-40"
                >
                  {downloadingKey === 'aap' ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : downloadSuccessKey === 'aap' ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Download className="w-3.5 h-3.5 text-purple-400" />
                  )}
                  Export AAP Plan
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Section 2: Outcome-Based Education (OBE) Package */}
        <div>
          <div className="flex items-center gap-2 mb-3 px-1">
            <Sparkles className="w-4 h-4 text-emerald-400" />
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">
              2. Outcome-Based Education (OBE) Package
            </h3>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Course Outcomes Card */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex flex-col justify-between shadow-lg hover:border-slate-700 transition">
              <div className="flex items-start gap-4">
                <div className="p-3 rounded-xl bg-brand-500/10 text-brand-400 shrink-0">
                  <Layers className="w-6 h-6" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h4 className="font-bold text-white text-sm">Course Outcomes (COs) & Bloom Analysis</h4>
                    {items.course_outcomes?.count > 0 && (
                      <span className="px-2 py-0.5 rounded-full bg-brand-500/10 text-brand-400 font-mono text-[10px] font-bold">
                        {items.course_outcomes.count} COs
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-400 mt-1">
                    Formal competency statements with Bloom cognitive classification and distribution analysis.
                  </p>
                </div>
              </div>

              <div className="mt-5 pt-4 border-t border-slate-800/80 flex items-center justify-between">
                <span className="text-[11px] font-mono text-slate-400">Format: .DOCX</span>
                <button
                  onClick={() => handleDownload('co', subject.id, 'CO')}
                  disabled={!items.course_outcomes?.available || downloadingKey === 'co'}
                  className="inline-flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition disabled:opacity-40"
                >
                  {downloadingKey === 'co' ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : downloadSuccessKey === 'co' ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Download className="w-3.5 h-3.5 text-brand-400" />
                  )}
                  Export COs
                </button>
              </div>
            </div>

            {/* Learning Outcomes Card */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex flex-col justify-between shadow-lg hover:border-slate-700 transition">
              <div className="flex items-start gap-4">
                <div className="p-3 rounded-xl bg-cyan-500/10 text-cyan-400 shrink-0">
                  <GraduationCap className="w-6 h-6" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h4 className="font-bold text-white text-sm">Unit-Wise Learning Outcomes (LOs)</h4>
                    {items.learning_outcomes?.count > 0 && (
                      <span className="px-2 py-0.5 rounded-full bg-cyan-500/10 text-cyan-400 font-mono text-[10px] font-bold">
                        {items.learning_outcomes.count} LOs
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-400 mt-1">
                    Granular unit-level lesson objectives ordered by increasing Bloom cognitive complexity.
                  </p>
                </div>
              </div>

              <div className="mt-5 pt-4 border-t border-slate-800/80 flex items-center justify-between">
                <span className="text-[11px] font-mono text-slate-400">Format: .DOCX</span>
                <button
                  onClick={() => handleDownload('lo', subject.id, 'LO')}
                  disabled={!items.learning_outcomes?.available || downloadingKey === 'lo'}
                  className="inline-flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition disabled:opacity-40"
                >
                  {downloadingKey === 'lo' ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : downloadSuccessKey === 'lo' ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Download className="w-3.5 h-3.5 text-cyan-400" />
                  )}
                  Export LOs
                </button>
              </div>
            </div>

            {/* CO-PO Articulation Matrix Card */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex flex-col justify-between shadow-lg hover:border-slate-700 transition">
              <div className="flex items-start gap-4">
                <div className="p-3 rounded-xl bg-amber-500/10 text-amber-400 shrink-0">
                  <Table className="w-6 h-6" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h4 className="font-bold text-white text-sm">CO-PO Articulation Matrix & Justifications</h4>
                    <span className="px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-400 font-mono text-[10px] font-bold">
                      PO1–PO12
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 mt-1">
                    NBA Articulation Matrix with correlation levels (1–3), course averages, and academic rationales.
                  </p>
                </div>
              </div>

              <div className="mt-5 pt-4 border-t border-slate-800/80 flex items-center justify-between">
                <span className="text-[11px] font-mono text-slate-400">Format: .DOCX (Landscape)</span>
                <button
                  onClick={() => handleDownload('copo', subject.id, 'PO_PI')}
                  disabled={!items.copo_matrix?.available || downloadingKey === 'copo'}
                  className="inline-flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition disabled:opacity-40"
                >
                  {downloadingKey === 'copo' ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : downloadSuccessKey === 'copo' ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Download className="w-3.5 h-3.5 text-amber-400" />
                  )}
                  Export CO-PO Matrix
                </button>
              </div>
            </div>

            {/* Comprehensive OBE Matrix Card */}
            <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex flex-col justify-between shadow-lg hover:border-slate-700 transition">
              <div className="flex items-start gap-4">
                <div className="p-3 rounded-xl bg-rose-500/10 text-rose-400 shrink-0">
                  <Network className="w-6 h-6" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h4 className="font-bold text-white text-sm">Comprehensive OBE Traceability Matrix</h4>
                    <span className="px-2 py-0.5 rounded-full bg-rose-500/10 text-rose-400 font-mono text-[10px] font-bold">
                      CO→LO→PI→PO
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 mt-1">
                    Full alignment report mapping Course Outcomes through Units, LOs, Bloom tiers, PIs, and POs.
                  </p>
                </div>
              </div>

              <div className="mt-5 pt-4 border-t border-slate-800/80 flex items-center justify-between">
                <span className="text-[11px] font-mono text-slate-400">Format: .DOCX (Landscape)</span>
                <button
                  onClick={() => handleDownload('obe', subject.id, 'OBE_MATRIX')}
                  disabled={!items.obe_matrix?.available || downloadingKey === 'obe'}
                  className="inline-flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition disabled:opacity-40"
                >
                  {downloadingKey === 'obe' ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : downloadSuccessKey === 'obe' ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Download className="w-3.5 h-3.5 text-rose-400" />
                  )}
                  Export OBE Matrix
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Section 3: Assessment Repository & Question Bank */}
        <div>
          <div className="flex items-center gap-2 mb-3 px-1">
            <HelpCircle className="w-4 h-4 text-amber-400" />
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">
              3. Question Bank & Assessment Repository
            </h3>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex flex-col sm:flex-row items-center justify-between gap-4 shadow-lg hover:border-slate-700 transition">
            <div className="flex items-center gap-4">
              <div className="p-3 rounded-xl bg-amber-500/10 text-amber-400 shrink-0">
                <HelpCircle className="w-6 h-6" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h4 className="font-bold text-white text-sm">Subject Question Bank Repository</h4>
                  {items.question_bank?.count > 0 && (
                    <span className="px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-400 font-mono text-[10px] font-bold">
                      {items.question_bank.count} Questions
                    </span>
                  )}
                </div>
                <p className="text-xs text-slate-400 mt-1 max-w-xl">
                  Curated questions with Bloom cognitive tags, marks allocation, model answers, and step marking schemes.
                </p>
              </div>
            </div>

            <div className="flex items-center gap-3 shrink-0">
              <button
                onClick={() => handleDownload('qb', subject.id, 'QUESTION_BANK', { includeAnswerKey: true })}
                disabled={!items.question_bank?.available || downloadingKey === 'qb'}
                className="inline-flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition disabled:opacity-40"
              >
                {downloadingKey === 'qb' ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : downloadSuccessKey === 'qb' ? (
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                ) : (
                  <Download className="w-3.5 h-3.5 text-amber-400" />
                )}
                Export Question Bank (with Solutions)
              </button>
            </div>
          </div>
        </div>

        {/* Section 4: Examination Papers (MSE & ESE) */}
        <div>
          <div className="flex items-center gap-2 mb-3 px-1">
            <FileCheck2 className="w-4 h-4 text-brand-400" />
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">
              4. Examination Papers & Marking Schemes
            </h3>
          </div>

          {(items.exams?.sub_items || []).length === 0 ? (
            <div className="bg-slate-900 border border-dashed border-slate-800 rounded-2xl p-6 text-center text-xs text-slate-500">
              No examination papers generated yet. Create MSE or ESE papers in the MSE & ESE tab.
            </div>
          ) : (
            <div className="space-y-3">
              {(items.exams?.sub_items || []).map((ex) => (
                <div
                  key={ex.id}
                  className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex flex-col sm:flex-row items-center justify-between gap-4 shadow-lg hover:border-slate-700 transition"
                >
                  <div className="flex items-center gap-4">
                    <div className="p-3 rounded-xl bg-brand-500/10 text-brand-400 shrink-0">
                      <FileCheck2 className="w-6 h-6" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 rounded bg-brand-500/10 text-brand-400 font-mono text-[11px] font-bold">
                          {ex.exam_type}
                        </span>
                        <h4 className="font-bold text-white text-sm">{ex.title}</h4>
                        <span className="text-[10px] px-2 py-0.5 rounded font-mono text-slate-400 bg-slate-800">
                          {ex.status}
                        </span>
                      </div>
                      <p className="text-xs text-slate-400 mt-1">
                        Total Marks: {ex.total_marks}M • Printable institutional paper format
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      onClick={() => handleDownload(`exam_${ex.id}`, ex.id, 'EXAM')}
                      disabled={downloadingKey === `exam_${ex.id}`}
                      className="inline-flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition"
                    >
                      {downloadingKey === `exam_${ex.id}` ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : downloadSuccessKey === `exam_${ex.id}` ? (
                        <Check className="w-3.5 h-3.5 text-emerald-400" />
                      ) : (
                        <Download className="w-3.5 h-3.5 text-brand-400" />
                      )}
                      Question Paper
                    </button>

                    {ex.has_answer_key && (
                      <button
                        onClick={() => handleDownload(`ak_${ex.id}`, ex.id, 'ANSWER_KEY')}
                        disabled={downloadingKey === `ak_${ex.id}`}
                        className="inline-flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition"
                      >
                        {downloadingKey === `ak_${ex.id}` ? (
                          <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        ) : downloadSuccessKey === `ak_${ex.id}` ? (
                          <Check className="w-3.5 h-3.5 text-emerald-400" />
                        ) : (
                          <KeyRound className="w-3.5 h-3.5 text-purple-400" />
                        )}
                        Answer Key & Rubrics
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Section 5: Continuous Assessment Assignments */}
        <div>
          <div className="flex items-center gap-2 mb-3 px-1">
            <FileText className="w-4 h-4 text-indigo-400" />
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">
              5. Continuous Assessment Assignments
            </h3>
          </div>

          {(items.assignments?.sub_items || []).length === 0 ? (
            <div className="bg-slate-900 border border-dashed border-slate-800 rounded-2xl p-6 text-center text-xs text-slate-500">
              No continuous assessment assignments generated yet. Create assignments in the Assignments tab.
            </div>
          ) : (
            <div className="space-y-3">
              {(items.assignments?.sub_items || []).map((asg) => (
                <div
                  key={asg.id}
                  className="bg-slate-900 border border-slate-800 rounded-2xl p-5 flex flex-col sm:flex-row items-center justify-between gap-4 shadow-lg hover:border-slate-700 transition"
                >
                  <div className="flex items-center gap-4">
                    <div className="p-3 rounded-xl bg-indigo-500/10 text-indigo-400 shrink-0">
                      <FileText className="w-6 h-6" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <h4 className="font-bold text-white text-sm">{asg.title}</h4>
                        <span className="text-[10px] px-2 py-0.5 rounded font-mono text-brand-400 bg-brand-500/10">
                          {asg.total_marks} Marks
                        </span>
                      </div>
                      <p className="text-xs text-slate-400 mt-1">
                        Continuous assessment homework set with cognitive Bloom ratings
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleDownload(`asg_${asg.id}`, asg.id, 'ASSIGNMENT')}
                      disabled={downloadingKey === `asg_${asg.id}`}
                      className="inline-flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition"
                    >
                      {downloadingKey === `asg_${asg.id}` ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : downloadSuccessKey === `asg_${asg.id}` ? (
                        <Check className="w-3.5 h-3.5 text-emerald-400" />
                      ) : (
                        <Download className="w-3.5 h-3.5 text-indigo-400" />
                      )}
                      Export Assignment Paper
                    </button>

                    <button
                      onClick={() => handleDownload(`asg_sol_${asg.id}`, asg.id, 'ASSIGNMENT', { includeAnswerKey: true })}
                      disabled={downloadingKey === `asg_sol_${asg.id}`}
                      className="inline-flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-750 text-white font-semibold text-xs rounded-xl border border-slate-700 transition"
                      title="Include Model Answers in DOCX"
                    >
                      {downloadingKey === `asg_sol_${asg.id}` ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      ) : downloadSuccessKey === `asg_sol_${asg.id}` ? (
                        <Check className="w-3.5 h-3.5 text-emerald-400" />
                      ) : (
                        <KeyRound className="w-3.5 h-3.5 text-purple-400" />
                      )}
                      With Model Answers
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
