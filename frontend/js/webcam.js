export function initWebcam({ onPredict, onError, onResult }) {
  const video = document.getElementById("webcam-video");
  const roiBox = document.getElementById("roi-box");
  const viewport = document.querySelector(".webcam-viewport");
  const placeholder = document.getElementById("webcam-placeholder");
  const btnToggle = document.getElementById("btn-toggle-cam");
  const btnCapture = document.getElementById("btn-capture-cam");
  const chkAuto = document.getElementById("chk-auto-predict");
  const handSelect = document.getElementById("hand-select");
  const statusMsg = document.getElementById("cam-status");
  const deviceWrap = document.getElementById("cam-device-wrap");
  const cameraSelect = document.getElementById("camera-select");

  const AUTO_PREDICT_INTERVAL_MS = 220;
  const AUTO_SAVE_COOLDOWN_MS = 2500;

  let stream = null;
  let isRunning = false;
  let isPredicting = false;
  let pendingCapture = false;
  let autoTimer = null;
  let lastAutoSaveAt = 0;
  let selectedDeviceId = null;

  const cropCanvas = document.createElement("canvas");
  cropCanvas.width = 224;
  cropCanvas.height = 224;
  const ctx = cropCanvas.getContext("2d");

  function setStatus(text, show = true) {
    if (!statusMsg) return;
    statusMsg.textContent = text;
    statusMsg.hidden = !show;
  }

  function setRoiFeedback(state) {

    roiBox.classList.remove("success", "warning");
    if (state === "success") roiBox.classList.add("success");
    else if (state === "warning") roiBox.classList.add("warning");
  }

  function applyMirror() {
    // Luôn hiển thị video dạng gương cho dễ căn chỉnh tay vào khung ROI
    video.classList.add("mirrored");
  }

  function isPhoneOrVirtualCamera(label) {
    const l = (label || "").toLowerCase();
    return (
      l.includes("phone") ||
      l.includes("điện thoại") ||
      l.includes("link to windows") ||
      l.includes("droidcam") ||
      l.includes("iriun") ||
      l.includes("epoccam") ||
      l.includes("camo") ||
      l.includes("continuity") ||
      l.includes("virtual")
    );
  }

  async function updateDeviceList() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const videoDevices = devices.filter((d) => d.kind === "videoinput");

      if (videoDevices.length === 0) return;

      const localDevices = videoDevices.filter((d) => !isPhoneOrVirtualCamera(d.label));
      const targetDevices = localDevices.length > 0 ? localDevices : videoDevices;

      if (cameraSelect) {
        cameraSelect.replaceChildren(
          ...videoDevices.map((d, idx) => {
            const opt = document.createElement("option");
            opt.value = d.deviceId;
            const isPhone = isPhoneOrVirtualCamera(d.label);
            opt.textContent = d.label
              ? `${d.label}${isPhone ? " (Phone/Virtual)" : " (Máy tính)"}`
              : `Camera ${idx + 1}`;
            if (isPhone) {
              opt.style.color = "#999";
            }
            return opt;
          })
        );

        if (deviceWrap) {
          deviceWrap.hidden = videoDevices.length <= 1;
        }

        if (!selectedDeviceId) {
          selectedDeviceId = targetDevices[0].deviceId;
          cameraSelect.value = selectedDeviceId;
        }
      }
    } catch (err) {
      console.warn("Không thể lấy danh sách camera:", err);
    }
  }

  async function startWebcam() {
    try {
      setStatus("Đang khởi động camera của máy tính...");

      await updateDeviceList();

      const videoConstraints = {
        width: { ideal: 640 },
        height: { ideal: 480 },
      };

      if (selectedDeviceId) {
        videoConstraints.deviceId = { exact: selectedDeviceId };
      }

      stream = await navigator.mediaDevices.getUserMedia({
        video: videoConstraints,
        audio: false,
      });

      video.srcObject = stream;
      await video.play();

      isRunning = true;
      placeholder.hidden = true;
      btnToggle.textContent = "Tắt Webcam";
      btnToggle.classList.add("danger");
      btnCapture.disabled = false;
      applyMirror();

      await updateDeviceList();

      const track = stream.getVideoTracks()[0];
      const activeLabel = track ? track.label : "";
      if (isPhoneOrVirtualCamera(activeLabel)) {
        setStatus(`Đang dùng: ${activeLabel}. Bạn có thể chọn camera máy tính ở mục bên dưới.`);
      } else {
        setStatus("Webcam máy tính đang hoạt động · Đưa tay vào ô vuông cố định.");
      }

      if (chkAuto.checked) {
        startAutoPredict();
      }
    } catch (err) {
      console.error("Lỗi truy cập webcam:", err);
      let msg = "Không thể mở webcam máy tính. Vui lòng cấp quyền camera trong trình duyệt.";
      if (err.name === "NotFoundError" || err.name === "DevicesNotFoundError") {
        msg = "Không tìm thấy thiết bị webcam trên máy tính.";
      } else if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
        msg = "Bạn đã từ chối quyền camera. Hãy bấm vào biểu tượng camera trên thanh địa chỉ để cấp quyền.";
      } else if (err.name === "OverconstrainedError") {

        selectedDeviceId = null;
        try {
          stream = await navigator.mediaDevices.getUserMedia({
            video: { width: { ideal: 640 }, height: { ideal: 480 } },
            audio: false,
          });
          video.srcObject = stream;
          await video.play();
          isRunning = true;
          placeholder.hidden = true;
          btnToggle.textContent = "Tắt Webcam";
          btnToggle.classList.add("danger");
          btnCapture.disabled = false;
          applyMirror();
          setStatus("Webcam máy tính đang hoạt động.");
          if (chkAuto.checked) startAutoPredict();
          return;
        } catch {
          msg = "Lỗi thiết bị camera máy tính.";
        }
      }
      setStatus(msg);
      onError(msg);
      stopWebcam();
    }
  }

  function stopWebcam() {
    isRunning = false;
    pendingCapture = false;
    stopAutoPredict();

    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      stream = null;
    }
    video.srcObject = null;
    placeholder.hidden = false;
    btnToggle.textContent = "Bật Webcam";
    btnToggle.classList.remove("danger");
    btnCapture.disabled = true;
    setRoiFeedback("reset");
    setStatus("Webcam đã tắt.", false);
  }

  function captureRoiBlob() {
    return new Promise((resolve) => {
      if (!video || !video.videoWidth || !video.videoHeight) {
        return resolve(null);
      }

      const vw = video.videoWidth;
      const vh = video.videoHeight;
      const vRect = viewport.getBoundingClientRect();
      const rRect = roiBox.getBoundingClientRect();

      const videoRatio = vw / vh;
      const viewportRatio = vRect.width / vRect.height;
      let renderedWidth, renderedHeight, offsetX, offsetY;

      if (viewportRatio > videoRatio) {
        renderedWidth = vRect.width;
        renderedHeight = vRect.width / videoRatio;
        offsetX = 0;
        offsetY = (vRect.height - renderedHeight) / 2;
      } else {
        renderedWidth = vRect.height * videoRatio;
        renderedHeight = vRect.height;
        offsetX = (vRect.width - renderedWidth) / 2;
        offsetY = 0;
      }

      const relX = rRect.left - vRect.left - offsetX;
      const relY = rRect.top - vRect.top - offsetY;
      const scale = vw / renderedWidth;

      let sx = relX * scale;
      let sy = relY * scale;
      const sWidth = rRect.width * scale;
      const sHeight = rRect.height * scale;

      // Video hiển thị đang lật gương (scaleX(-1)), nên quy đổi sx về tọa độ gốc của stream
      sx = vw - (sx + sWidth);

      sx = Math.max(0, Math.min(vw - sWidth, sx));
      sy = Math.max(0, Math.min(vh - sHeight, sy));

      ctx.clearRect(0, 0, cropCanvas.width, cropCanvas.height);

      // Bộ dữ liệu Sign Language MNIST dùng ảnh bàn tay trái; nếu người dùng đưa tay phải thì lật ngang ảnh gửi model
      const isRightHand = !handSelect || handSelect.value === "right";
      if (isRightHand) {
        ctx.save();
        ctx.translate(cropCanvas.width, 0);
        ctx.scale(-1, 1);
        ctx.drawImage(video, sx, sy, sWidth, sHeight, 0, 0, cropCanvas.width, cropCanvas.height);
        ctx.restore();
      } else {
        ctx.drawImage(video, sx, sy, sWidth, sHeight, 0, 0, cropCanvas.width, cropCanvas.height);
      }

      cropCanvas.toBlob(
        (blob) => resolve(blob),
        "image/jpeg",
        0.92
      );
    });
  }

  async function predictCurrentFrame({ save = false, source = null } = {}) {
    if (!isRunning || isPredicting) return null;
    isPredicting = true;

    try {
      const blob = await captureRoiBlob();
      if (!blob || !isRunning) return null;

      const result = await onPredict(blob, {
        source: source || (save ? "webcam_capture" : "webcam_live"),
        save,
      });
      if (result) {
        if (result.low_confidence) {
          setRoiFeedback("warning");
        } else {
          setRoiFeedback("success");
        }
        if (onResult) onResult(result);
      }
      return result;
    } catch (err) {
      console.warn("Lỗi nhận diện frame:", err);
      return null;
    } finally {
      isPredicting = false;
      if (pendingCapture && isRunning) {
        pendingCapture = false;
        predictCurrentFrame({ save: true });
      }
    }
  }

  function startAutoPredict() {
    stopAutoPredict();
    async function loop() {
      if (!isRunning || !chkAuto.checked) return;
      const canAutoSave = Date.now() - lastAutoSaveAt >= AUTO_SAVE_COOLDOWN_MS;
      const result = await predictCurrentFrame({ save: canAutoSave, source: "webcam_live" });
      if (result && result.saved_id) {
        lastAutoSaveAt = Date.now();
      }
      if (isRunning && chkAuto.checked) {
        autoTimer = setTimeout(loop, AUTO_PREDICT_INTERVAL_MS);
      }
    }
    loop();
  }

  function stopAutoPredict() {
    if (autoTimer) {
      clearTimeout(autoTimer);
      autoTimer = null;
    }
  }

  btnToggle.addEventListener("click", () => {
    if (isRunning) stopWebcam();
    else startWebcam();
  });

  btnCapture.addEventListener("click", () => {
    if (!isRunning) return;
    if (isPredicting) {
      pendingCapture = true;
      return;
    }
    predictCurrentFrame({ save: true });
  });

  chkAuto.addEventListener("change", () => {
    if (chkAuto.checked && isRunning) {
      startAutoPredict();
    } else {
      stopAutoPredict();
    }
  });


  if (cameraSelect) {
    cameraSelect.addEventListener("change", async (e) => {
      selectedDeviceId = e.target.value;
      if (isRunning) {
        stopWebcam();
        await startWebcam();
      }
    });
  }

  return {
    start: startWebcam,
    stop: stopWebcam,
    isRunning: () => isRunning,
  };
}
