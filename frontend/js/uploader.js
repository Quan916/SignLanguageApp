const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("file");

export function initUploader({ onFile, onReject, getMaxBytes }) {
  function accept(file) {
    if (!file) return;
    if (!file.type.startsWith("image/")) return onReject("File được chọn không phải là ảnh.");
    if (file.size > getMaxBytes()) {
      return onReject(`Ảnh quá lớn (tối đa ${(getMaxBytes() / 1048576).toFixed(0)} MB).`);
    }
    onFile(file);
  }

  fileInput.addEventListener("change", () => accept(fileInput.files[0]));

  ["dragenter", "dragover"].forEach((ev) =>
    dropzone.addEventListener(ev, (e) => { e.preventDefault(); dropzone.classList.add("drag"); }));
  ["dragleave", "drop"].forEach((ev) =>
    dropzone.addEventListener(ev, (e) => { e.preventDefault(); dropzone.classList.remove("drag"); }));
  dropzone.addEventListener("drop", (e) => accept(e.dataTransfer.files[0]));

  dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); }
  });

  document.addEventListener("paste", (e) => {
    const item = [...(e.clipboardData?.items || [])].find((i) => i.type.startsWith("image/"));
    if (item) accept(item.getAsFile());
  });
}
