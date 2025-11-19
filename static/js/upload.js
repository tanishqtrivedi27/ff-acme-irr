document.addEventListener("DOMContentLoaded", () => {
    const uploadContainer = document.getElementById("upload-container");
    const fileInput = document.getElementById("file-input");
    const progressContainer = document.getElementById("progress-container");
    const progressBar = document.getElementById("progress");
    const statusText = document.getElementById("status");
    const errorText = document.getElementById("error");
    const detailsText = document.getElementById("details");

    let pollingInterval = null;

    uploadContainer.addEventListener("click", () => {
        fileInput.click();
    });

    ["dragenter", "dragover", "dragleave", "drop"].forEach((eventName) => {
        uploadContainer.addEventListener(eventName, preventDefaults, false);
        document.body.addEventListener(eventName, preventDefaults, false);
    });

    ["dragenter", "dragover"].forEach((eventName) => {
        uploadContainer.addEventListener(eventName, highlight, false);
    });

    ["dragleave", "drop"].forEach((eventName) => {
        uploadContainer.addEventListener(eventName, unhighlight, false);
    });

    uploadContainer.addEventListener("drop", handleDrop, false);
    fileInput.addEventListener("change", handleFiles, false);

    function preventDefaults(event) {
        event.preventDefault();
        event.stopPropagation();
    }

    function highlight() {
        uploadContainer.style.borderColor = "#4CAF50";
        uploadContainer.style.backgroundColor = "#e8f5e9";
    }

    function unhighlight() {
        uploadContainer.style.borderColor = "#ccc";
        uploadContainer.style.backgroundColor = "";
    }

    function handleDrop(event) {
        const dt = event.dataTransfer;
        const files = dt?.files || [];
        handleFiles({ target: { files } });
    }

    function handleFiles(event) {
        const files = event.target?.files || [];
        if (files.length > 0) {
            uploadFile(files[0]);
        }
    }

    async function uploadFile(file) {
        if (!file.name.endsWith(".csv")) {
            showError("Please upload a CSV file");
            return;
        }

        const formData = new FormData();
        formData.append("file", file);

        progressContainer.style.display = "block";
        errorText.textContent = "";
        updateProgress(0, "Starting upload...");
        detailsText.textContent = "";

        try {
            const xhr = new XMLHttpRequest();

            xhr.upload.onprogress = (event) => {
                if (event.lengthComputable) {
                    const percentComplete = Math.round(
                        (event.loaded / event.total) * 100,
                    );
                    updateProgress(percentComplete, `Uploading: ${percentComplete}%`);
                }
            };

            xhr.onload = () => {
                if (xhr.status === 202) {
                    const response = JSON.parse(xhr.responseText);
                    const jobId = response.job_id;
                    updateProgress(30, "File uploaded. Processing...");
                    startPolling(jobId);
                } else {
                    const errorResponse = safeJsonParse(xhr.responseText);
                    const error = errorResponse?.detail || "Error uploading file";
                    showError(error);
                }
            };

            xhr.onerror = () => {
                showError("Error uploading file. Please try again.");
            };

            xhr.open("POST", "/api/v1/import/products", true);
            xhr.send(formData);
        } catch (error) {
            console.error("Upload error:", error);
            showError("An error occurred while uploading the file");
        }
    }

    function safeJsonParse(value) {
        try {
            return JSON.parse(value);
        } catch (error) {
            return null;
        }
    }

    function startPolling(jobId) {
        if (pollingInterval) {
            clearInterval(pollingInterval);
        }

        pollStatus(jobId);
        pollingInterval = setInterval(() => pollStatus(jobId), 2000);
    }

    async function pollStatus(jobId) {
        try {
            const response = await fetch(`/api/v1/import/status/${jobId}`);

            if (response.status === 404) {
                updateProgress(0, "Job not found");
                detailsText.textContent = "";
                stopPolling();
                return;
            }

            if (!response.ok) {
                throw new Error("Failed to fetch job status");
            }

            const data = await response.json();
            const percent = data.percentage ?? 0;

            updateProgress(percent, `Status: ${data.status ?? "processing"}`);
            detailsText.textContent = `Processed ${data.processed_rows}/${data.total_rows} rows. Errors: ${data.error_rows}. Message: ${data.message || "Working..."}`;

            if (shouldStopPolling(data)) {
                stopPolling();
            }
        } catch (error) {
            console.error("Polling error:", error);
            showError("Error while checking job status.");
            stopPolling();
        }
    }

    function shouldStopPolling(data) {
        if (!data) {
            return true;
        }

        const status = (data.status || "").toLowerCase();
        const message = (data.message || "").toLowerCase();

        if (status === "completed" || status === "failed") {
            return true;
        }

        if (data.percentage && data.percentage >= 100) {
            return true;
        }

        if (message.includes("job not found")) {
            return true;
        }

        return false;
    }

    function stopPolling() {
        if (pollingInterval) {
            clearInterval(pollingInterval);
            pollingInterval = null;
        }
    }

    function updateProgress(percent, message) {
        progressBar.style.width = `${percent}%`;
        statusText.textContent = message;
    }

    function showError(message) {
        errorText.textContent = message;
        progressContainer.style.display = "none";
        detailsText.textContent = "";
        stopPolling();
    }
});
