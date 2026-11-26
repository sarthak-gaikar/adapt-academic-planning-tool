import api from '../services/api';

/**
 * Triggers a document export on the backend and initiates direct browser download.
 *
 * @param {Object} options
 * @param {string} options.sourceId - Entity ID or Subject ID
 * @param {string} options.sourceType - SYLLABUS | CO | LO | PO_PI | OBE_MATRIX | AAP | QUESTION_BANK | EXAM | ANSWER_KEY | ASSIGNMENT | COURSE_DOSSIER
 * @param {string} [options.format='DOCX'] - Format of export
 * @param {boolean} [options.includeAnswerKey=false] - Whether to include solutions
 * @param {number} [options.unitFilter] - Optional unit filter for QB
 * @param {string} [options.coFilter] - Optional CO filter for QB
 * @param {string} [options.customFilename] - Fallback filename
 * @returns {Promise<{success: boolean, filename: string}>}
 */
export const downloadDocument = async ({
  sourceId,
  sourceType,
  format = 'DOCX',
  includeAnswerKey = false,
  unitFilter = null,
  coFilter = null,
  customFilename = null,
}) => {
  try {
    const payload = {
      source_id: sourceId,
      source_type: sourceType,
      format,
      include_co_bloom_tags: true,
      include_answer_key: includeAnswerKey,
    };
    if (unitFilter !== null && unitFilter !== undefined) {
      payload.unit_filter = unitFilter;
    }
    if (coFilter) {
      payload.co_filter = coFilter;
    }

    const res = await api.post('/export', payload);
    const { download_url, filename } = res.data;

    // Trigger browser file download
    const link = document.createElement('a');
    link.href = download_url;
    link.setAttribute('download', filename || customFilename || `${sourceType.toLowerCase()}.docx`);
    document.body.appendChild(link);
    link.click();
    link.remove();

    return { success: true, filename };
  } catch (err) {
    console.error('Export download error:', err);
    const errMsg = err.response?.data?.detail || err.message || 'Export failed';
    throw new Error(errMsg);
  }
};
