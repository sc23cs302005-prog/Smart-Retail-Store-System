import { useMemo, useRef, useState } from "react";
import { Upload, FileSpreadsheet, CheckCircle, Trash2, Cpu, AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { motion } from "framer-motion";

type UploadApiResponse = {
  preview: Array<Record<string, unknown>>;
  total_rows: number;
  cleaned_rows: number;
  dropped_rows: number;
  warnings: string[];
};

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const ALLOWED_EXTENSIONS = ["csv", "xls", "xlsx"];

const formatColumnLabel = (columnName: string) =>
  columnName
    .replace(/_/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());

const formatCellValue = (value: unknown) => {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  if (typeof value === "number") {
    return Number.isInteger(value) ? value.toString() : value.toFixed(2);
  }
  return String(value);
};

const formatFileSize = (bytes: number) => {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
};

const UploadPage = () => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploaded, setUploaded] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [previewRows, setPreviewRows] = useState<Array<Record<string, unknown>>>([]);
  const [summary, setSummary] = useState<UploadApiResponse | null>(null);

  const previewColumns = useMemo(() => {
    if (!previewRows.length) {
      return [] as string[];
    }
    return Object.keys(previewRows[0]);
  }, [previewRows]);

  const clearUploadState = () => {
    setSelectedFile(null);
    setUploaded(false);
    setUploading(false);
    setErrorMessage(null);
    setPreviewRows([]);
    setSummary(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const uploadDataset = async (file: File) => {
    const extension = file.name.split(".").pop()?.toLowerCase() || "";
    if (!ALLOWED_EXTENSIONS.includes(extension)) {
      setErrorMessage("Only .csv, .xls, and .xlsx files are supported.");
      return;
    }

    setSelectedFile(file);
    setUploaded(false);
    setUploading(true);
    setErrorMessage(null);

    try {
      const formData = new FormData();
      formData.append("file", file);

      const response = await fetch(`${API_BASE_URL}/upload`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();
      if (!response.ok) {
        const detail = typeof data?.detail === "string" ? data.detail : "Upload failed.";
        throw new Error(detail);
      }

      const payload = data as UploadApiResponse;
      setSummary(payload);
      setPreviewRows(payload.preview || []);
      setUploaded(true);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Upload failed.";
      setErrorMessage(message);
      setUploaded(false);
      setPreviewRows([]);
      setSummary(null);
    } finally {
      setUploading(false);
    }
  };

  const handleFileChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    await uploadDataset(file);
  };

  const handleDrop = async (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    const file = event.dataTransfer.files?.[0];
    if (!file) {
      return;
    }
    await uploadDataset(file);
  };

  const openFilePicker = () => {
    if (!uploading) {
      fileInputRef.current?.click();
    }
  };

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold">Upload Vendor Data</h1>
        <p className="text-muted-foreground text-sm">Upload vendor transaction data to power decision intelligence.</p>
      </div>

      {/* Upload Box */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        onClick={openFilePicker}
        onDragOver={(event) => event.preventDefault()}
        onDrop={handleDrop}
        className="glass-card-hover rounded-2xl p-12 text-center cursor-pointer border-2 border-dashed border-border hover:border-primary/50 transition-colors"
      >
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          accept=".csv,.xls,.xlsx"
          onClick={(event) => {
            event.currentTarget.value = "";
          }}
          onChange={handleFileChange}
        />

        {!uploaded && !uploading ? (
          <div className="space-y-4">
            <div className="h-16 w-16 rounded-2xl gradient-primary flex items-center justify-center mx-auto">
              <Upload className="h-8 w-8 text-primary-foreground" />
            </div>
            <div>
              <p className="font-semibold">Drag & Drop your Excel file here</p>
              <p className="text-sm text-muted-foreground mt-1">or click to browse — .xlsx, .xls, .csv supported</p>
            </div>
            <Button variant="outline">Browse Files</Button>
          </div>
        ) : uploading ? (
          <div className="space-y-3">
            <Cpu className="h-12 w-12 text-primary mx-auto animate-spin" />
            <div>
              <p className="font-medium">Uploading and processing dataset...</p>
              {selectedFile ? (
                <p className="text-sm text-muted-foreground mt-1">{selectedFile.name}</p>
              ) : null}
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            <CheckCircle className="h-12 w-12 text-success mx-auto" />
            <div className="flex items-center justify-center gap-2">
              <FileSpreadsheet className="h-5 w-5 text-primary" />
              <span className="font-medium">{selectedFile?.name}</span>
              {selectedFile ? (
                <span className="text-xs text-muted-foreground">({formatFileSize(selectedFile.size)})</span>
              ) : null}
            </div>
          </div>
        )}
      </motion.div>

      {errorMessage ? (
        <div className="rounded-xl border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive flex items-start gap-2">
          <AlertTriangle className="h-4 w-4 mt-0.5" />
          <span>{errorMessage}</span>
        </div>
      ) : null}

      {/* File Preview */}
      {uploaded && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-card rounded-2xl p-6 space-y-4"
        >
          <h3 className="font-semibold">Data Preview</h3>

          {summary ? (
            <div className="grid sm:grid-cols-3 gap-3 text-sm">
              <div className="rounded-xl bg-secondary/40 p-3">
                <p className="text-muted-foreground">Total Rows</p>
                <p className="font-semibold">{summary.total_rows}</p>
              </div>
              <div className="rounded-xl bg-secondary/40 p-3">
                <p className="text-muted-foreground">Cleaned Rows</p>
                <p className="font-semibold">{summary.cleaned_rows}</p>
              </div>
              <div className="rounded-xl bg-secondary/40 p-3">
                <p className="text-muted-foreground">Dropped Rows</p>
                <p className="font-semibold">{summary.dropped_rows}</p>
              </div>
            </div>
          ) : null}

          {summary?.warnings?.length ? (
            <div className="space-y-2">
              <p className="text-sm font-medium">Cleaning Warnings</p>
              <ul className="space-y-1 text-sm text-muted-foreground">
                {summary.warnings.map((warning) => (
                  <li key={warning}>- {warning}</li>
                ))}
              </ul>
            </div>
          ) : null}

          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-muted-foreground">
                  {previewColumns.map((columnName) => (
                    <th key={columnName} className="pb-3 font-medium whitespace-nowrap pr-4">
                      {formatColumnLabel(columnName)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {previewRows.map((row, i) => (
                  <tr key={i} className="border-b border-border/50 last:border-0">
                    {previewColumns.map((columnName) => (
                      <td key={columnName} className="py-3 whitespace-nowrap pr-4">
                        {formatCellValue(row[columnName])}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex gap-3 pt-2">
            <Button variant="gradient" onClick={openFilePicker}>
              <Upload className="h-4 w-4" />
              Browse Another Dataset
            </Button>
            <Button variant="outline" onClick={clearUploadState}>
              <Trash2 className="h-4 w-4" />
              Clear Data
            </Button>
          </div>
        </motion.div>
      )}
    </div>
  );
};

export default UploadPage;
