import { useEffect, useRef, useState } from "react";
import "./App.css";
import "./theme.css";
import Footer from "./Footer.jsx";

// Online (production) build mein wahi address use hota hai jahan se website khuli hai
const API_URL = import.meta.env.PROD ? "" : "http://127.0.0.1:8000";
// Online build mein Drive link zaroori hai (computer ki photos online band hain)
const LINK_REQUIRED = import.meta.env.PROD;

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function DrivePhoto({ match }) {
  const [failed, setFailed] = useState(false);
  return (
    <a href={match.view_url} target="_blank" rel="noreferrer">
      {failed ? (
        <div className="photo-fallback">
          <span>{match.filename}</span>
          <small>Open in Drive</small>
        </div>
      ) : (
        <img
          src={match.thumb_url}
          alt={match.filename}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
        />
      )}
    </a>
  );
}

function App() {
  const [backendStatus, setBackendStatus] = useState("Checking...");

  // Step 1: device se photo
  const photoInputRef = useRef(null);
  const [photoFile, setPhotoFile] = useState(null);
  const [photoPreview, setPhotoPreview] = useState(null);

  // Step 2: camera se live selfie
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [selfieFile, setSelfieFile] = useState(null);
  const [selfiePreview, setSelfiePreview] = useState(null);
  const [cameraOpen, setCameraOpen] = useState(false);
  const [cameraError, setCameraError] = useState("");

  // Verification (photo aur selfie ka match)
  const [verifyState, setVerifyState] = useState("idle");
  const [verifyMessage, setVerifyMessage] = useState("");
  const [token, setToken] = useState("");

  // Search
  const [driveLink, setDriveLink] = useState("");
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState("");
  const [message, setMessage] = useState("");
  const [matches, setMatches] = useState([]);
  const [fromDrive, setFromDrive] = useState(false);
  const [searchedLink, setSearchedLink] = useState("");

  // NEW: Download all
  const [downloading, setDownloading] = useState(false);
  const [downloadText, setDownloadText] = useState("");

  useEffect(() => {
    fetch(`${API_URL}/health`)
      .then((response) => {
        if (!response.ok) {
          throw new Error("Backend unavailable");
        }
        return response.json();
      })
      .then((data) => {
        setBackendStatus(data.status);
      })
      .catch(() => {
        setBackendStatus("Connection failed");
      });
  }, []);

  // Camera khulne ke baad video se stream jodna
  useEffect(() => {
    if (cameraOpen && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current;
    }
  }, [cameraOpen]);

  // Page band hone par camera band karna
  useEffect(() => {
    return () => stopStream();
  }, []);

  // Photo aur selfie dono aate hi apne aap verify karna
  useEffect(() => {
    if (!photoFile || !selfieFile) {
      setVerifyState("idle");
      setVerifyMessage("");
      setToken("");
      return;
    }

    let cancelled = false;

    async function verify() {
      setVerifyState("checking");
      setVerifyMessage("Checking if your photo and selfie match...");
      setToken("");
      try {
        const formData = new FormData();
        formData.append("photo", photoFile);
        formData.append("selfie", selfieFile);

        const response = await fetch(`${API_URL}/verify`, {
          method: "POST",
          body: formData,
        });
        if (!response.ok) {
          throw new Error("Verify failed");
        }
        const data = await response.json();
        if (cancelled) return;

        if (data.ok) {
          setVerifyState("verified");
          setVerifyMessage("Verified! Your photo and selfie match.");
          setToken(data.token);
        } else {
          setVerifyState("failed");
          setVerifyMessage(data.message);
        }
      } catch {
        if (cancelled) return;
        setVerifyState("failed");
        setVerifyMessage("Could not verify. Please check that the backend is running.");
      }
    }

    verify();
    return () => {
      cancelled = true;
    };
  }, [photoFile, selfieFile]);

  function clearResults() {
    setMatches([]);
    setMessage("");
    setDownloadText("");
  }

  function handlePhotoChosen(event) {
    const input = event.target;
    const file = input.files[0];
    if (!file) return;
    setPhotoFile(file);
    setPhotoPreview(URL.createObjectURL(file));
    clearResults();
    input.value = "";
  }

  function stopStream() {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
  }

  async function openCamera() {
    setCameraError("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user" },
        audio: false,
      });
      streamRef.current = stream;
      setCameraOpen(true);
    } catch {
      setCameraError(
        "Could not open the camera. Please allow camera permission in your browser."
      );
    }
  }

  function closeCamera() {
    stopStream();
    setCameraOpen(false);
  }

  function capturePhoto() {
    const video = videoRef.current;
    if (!video || !video.videoWidth) return;

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);

    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const file = new File([blob], "selfie.jpg", { type: "image/jpeg" });
        closeCamera();
        setSelfieFile(file);
        setSelfiePreview(URL.createObjectURL(file));
        clearResults();
      },
      "image/jpeg",
      0.92
    );
  }

  async function indexDriveFolder(link) {
    const query = `link=${encodeURIComponent(link)}`;

    const start = await fetch(`${API_URL}/drive/index?${query}`, {
      method: "POST",
    });
    const startData = await start.json();
    if (!startData.ok) {
      throw new Error(startData.message);
    }

    while (true) {
      const res = await fetch(`${API_URL}/drive/status?${query}`);
      const status = await res.json();
      if (!status.ok) {
        throw new Error(status.message);
      }
      if (status.status === "error") {
        throw new Error(status.message || "Indexing failed.");
      }
      if (status.status === "done") {
        return;
      }
      if (status.total > 0) {
        setProgress(`Scanning photos: ${status.done} / ${status.total}`);
      } else {
        setProgress("Reading your Drive folder...");
      }
      await sleep(2000);
    }
  }

  async function runSearch() {
    if (verifyState !== "verified" || !token) return;

    const link = driveLink.trim();
    const tokenQuery = `token=${encodeURIComponent(token)}`;

    setLoading(true);
    setMessage("");
    setMatches([]);
    setProgress("");
    setDownloadText("");

    try {
      let url = `${API_URL}/search?${tokenQuery}`;
      if (link) {
        await indexDriveFolder(link);
        url = `${API_URL}/drive/search?link=${encodeURIComponent(link)}&${tokenQuery}`;
      }

      setProgress("Matching your face...");
      const response = await fetch(url, { method: "POST" });
      if (!response.ok) {
        throw new Error("Search failed");
      }

      const data = await response.json();

      if (data.code === "verify_required") {
        setSelfieFile(null);
        setSelfiePreview(null);
        setMessage("Your verification expired. Please take a new selfie.");
        return;
      }

      setFromDrive(Boolean(link));
      setSearchedLink(link);
      setMatches(data.matches);
      if (!data.ok) {
        setMessage(data.message);
      } else if (data.matches.length === 0) {
        setMessage("No photos found. Try a clearer selfie in good light.");
      } else {
        setMessage(`We found ${data.matches.length} photos of you!`);
      }
    } catch (err) {
      if (err instanceof TypeError) {
        setMessage("Something went wrong. Please check that the backend is running.");
      } else {
        setMessage(err.message);
      }
    } finally {
      setLoading(false);
      setProgress("");
    }
  }

  // NEW: saari matched photos ki zip banakar download karna
  async function downloadAll() {
    if (!token || downloading) return;

    setDownloading(true);
    setDownloadText("Preparing your zip file...");
    try {
      const start = await fetch(
        `${API_URL}/download/start?token=${encodeURIComponent(token)}&link=${encodeURIComponent(searchedLink)}`,
        { method: "POST" }
      );
      const startData = await start.json();
      if (!startData.ok) {
        throw new Error(startData.message);
      }

      while (true) {
        const res = await fetch(
          `${API_URL}/download/status?job=${encodeURIComponent(startData.job)}`
        );
        const status = await res.json();
        if (!status.ok) {
          throw new Error(status.message);
        }
        if (status.status === "error") {
          throw new Error(status.message || "Download failed.");
        }
        if (status.status === "done") {
          setDownloadText(
            status.failed > 0
              ? `Done! ${status.failed} photo(s) could not be added.`
              : "Done! Your download is starting."
          );
          window.location.href = `${API_URL}/download/file?job=${encodeURIComponent(startData.job)}`;
          break;
        }
        setDownloadText(`Preparing zip: ${status.done} / ${status.total}`);
        await sleep(1500);
      }
    } catch (err) {
      if (err instanceof TypeError) {
        setDownloadText("Something went wrong. Please check that the backend is running.");
      } else {
        setDownloadText(err.message);
      }
    } finally {
      setDownloading(false);
    }
  }

    const canSearch =
    verifyState === "verified" && !loading && (!LINK_REQUIRED || driveLink.trim() !== "");

  return (
    <div className="app">
      <header>
        <h1>📸 PicFinder</h1>
        <p>Find your memories, instantly.</p>
      </header>

      <main>
        <section className="hero">
          <h2>Find Your Event Photos</h2>
          <p>Verify that it is really you, then discover your event memories.</p>

          <div className="status">
            Backend Status: <strong>{backendStatus}</strong>
          </div>

          <input
            type="file"
            accept="image/*"
            ref={photoInputRef}
            onChange={handlePhotoChosen}
            style={{ display: "none" }}
          />

          <div className="steps">
            <div className="step-card">
              <h3>1. Add your photo</h3>
              <p>Upload a clear photo of yourself from your device.</p>
              {photoPreview && (
                <img className="step-preview" src={photoPreview} alt="Your photo" />
              )}
              <button
                className="secondary"
                onClick={() => photoInputRef.current.click()}
                disabled={loading}
              >
                {photoFile ? "Change Photo" : "Choose Photo"}
              </button>
            </div>

            <div className="step-card">
              <h3>2. Take a live selfie</h3>
              <p>Use your camera. Gallery uploads are not allowed.</p>
              {selfiePreview && (
                <img className="step-preview" src={selfiePreview} alt="Your selfie" />
              )}
              <button className="secondary" onClick={openCamera} disabled={loading}>
                📷 {selfieFile ? "Retake Selfie" : "Use Camera"}
              </button>
            </div>
          </div>

          {cameraError && <p className="camera-error">{cameraError}</p>}

          {verifyMessage && (
            <div className={`verify-box ${verifyState}`}>{verifyMessage}</div>
          )}

                    <p className="field-label">
            3. Google Drive folder link{LINK_REQUIRED ? " (required)" : " (optional)"}
          </p>
          <input
            type="text"
            className="drive-input"
            placeholder="Paste Google Drive folder link"
            value={driveLink}
            onChange={(e) => setDriveLink(e.target.value)}
            disabled={loading}
          />

          <button className="search-btn" onClick={runSearch} disabled={!canSearch}>
            {loading ? "Searching..." : "Search"}
          </button>
          {verifyState !== "verified" && (
            <p className="hint">
              Add your photo and take a live selfie. Search unlocks when they match.
            </p>
          )}
        </section>

        {(message || loading) && (
          <section className="results">
            {loading && (
              <p>
                {progress ||
                  "Searching your photos... the first search can take a minute."}
              </p>
            )}
            {!loading && message && <p>{message}</p>}

            {/* NEW: Download all button */}
            {!loading && matches.length > 0 && (
              <div className="download-bar">
                <button
                  className="download-btn"
                  onClick={downloadAll}
                  disabled={downloading}
                >
                  {downloading ? "Please wait..." : `⬇ Download all (${matches.length})`}
                </button>
                {downloadText && <p className="download-text">{downloadText}</p>}
              </div>
            )}

            <div className="photo-grid">
              {matches.map((m) =>
                fromDrive ? (
                  <DrivePhoto key={m.file_id} match={m} />
                ) : (
                  <a
                    key={m.filename}
                    href={`${API_URL}${m.url}`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <img
                      src={`${API_URL}${m.url}`}
                      alt={m.filename}
                      loading="lazy"
                    />
                  </a>
                )
              )}
            </div>
          </section>
        )}

        {cameraOpen && (
          <div className="camera-overlay">
            <div className="camera-box">
              <video ref={videoRef} autoPlay playsInline muted />
              <p className="camera-tip">
                Look straight at the camera in good light, with only your face in the frame.
              </p>
              <div className="camera-actions">
                <button className="capture" onClick={capturePhoto}>
                  Take Selfie
                </button>
                <button className="cancel" onClick={closeCamera}>
                  Cancel
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
      
      <Footer />
    </div>
  );
}

export default App;
