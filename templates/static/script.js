async function analyzeDocument() {

    const fileInput = document.getElementById("fileInput");
    const status = document.getElementById("status");

    const file = fileInput.files[0];

    // ❌ No file
    if (!file) {
        status.innerText = "Please select a PDF file first.";
        return;
    }

    // ❌ Validate file type
    if (file.type !== "application/pdf") {
        status.innerText = "Only PDF files are allowed.";
        return;
    }

    status.innerText = "Uploading & processing...";
    
    // Disable button (if you have one)
    const btn = document.getElementById("analyzeBtn");
    if (btn) btn.disabled = true;

    const formData = new FormData();
    formData.append("file", file);

    try {
        const response = await fetch("/upload", {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        // ❌ Backend error
        if (!data.success) {
            status.innerText = "Error: " + data.error;
            if (btn) btn.disabled = false;
            return;
        }

        const extracted = data.extracted_data || {};

        // ✅ Safe rendering
        document.getElementById("patient").innerText =
            extracted.patient_name || "N/A";

        document.getElementById("diagnosis").innerText =
            extracted.diagnosis || "N/A";

        document.getElementById("medications").innerText =
            (extracted.medications || []).join(", ") || "None";

        document.getElementById("procedures").innerText =
            (extracted.procedures || []).join(", ") || "None";

        // ✅ Show FHIR JSON
        document.getElementById("fhirOutput").innerText =
            JSON.stringify(data.fhir_bundle || {}, null, 2);

        status.innerText = "Extraction complete ✅";

    } catch (error) {
        status.innerText = "Server error. Try again.";
        console.error("Error:", error);
    }

    if (btn) btn.disabled = false;
}
