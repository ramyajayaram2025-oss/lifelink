// Mobile menu open/close
const navToggle = document.getElementById("navToggle");
const navLinks = document.getElementById("navLinks");

if (navToggle && navLinks) {
  navToggle.addEventListener("click", function () {
    navLinks.classList.toggle("open");
  });
  navLinks.querySelectorAll("a").forEach(function (link) {
    link.addEventListener("click", function () {
      navLinks.classList.remove("open");
    });
  });
}

// Footer year
const yearSpan = document.getElementById("year");
if (yearSpan) {
  yearSpan.textContent = new Date().getFullYear();
}

// Find donors form on the homepage: simple check before submitting
const findForm = document.getElementById("findForm");
if (findForm) {
  findForm.addEventListener("submit", function (event) {
    const bloodGroup = document.getElementById("bg").value;
    if (!bloodGroup) {
      event.preventDefault();
      alert("Please select a blood group first.");
    }
  });
}

// Show or hide a password
document.querySelectorAll(".pw-toggle").forEach(function (button) {
  button.addEventListener("click", function () {
    const input = document.getElementById(button.dataset.target);
    if (!input) return;
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.textContent = show ? "Hide" : "Show";
  });
});

// Ask the browser for the current position ONE time (it is never tracked)
function getPositionOnce(onSuccess, onFail) {
  if (!navigator.geolocation) {
    onFail("Your browser does not support location sharing.");
    return;
  }
  navigator.geolocation.getCurrentPosition(
    function (position) {
      onSuccess(position.coords.latitude, position.coords.longitude);
    },
    function () {
      onFail("Location permission was denied or is unavailable. You can still use your city and area.");
    },
    { enableHighAccuracy: false, timeout: 10000, maximumAge: 0 }
  );
}

// Donor: share approximate location (only after the consent box is ticked)
const shareLocationBtn = document.getElementById("shareLocationBtn");
if (shareLocationBtn) {
  shareLocationBtn.addEventListener("click", function () {
    const consent = document.getElementById("location_consent");
    const status = document.getElementById("locationStatus");
    if (!consent.checked) {
      status.textContent = "Please tick the consent box first.";
      return;
    }
    status.textContent = "Waiting for your browser permission...";
    getPositionOnce(
      function (lat, lng) {
        document.getElementById("share_lat").value = lat;
        document.getElementById("share_lng").value = lng;
        document.getElementById("locationForm").submit();
      },
      function (message) {
        status.textContent = message;
      }
    );
  });
}

// Hospital: use the current location for ONE search (it is not saved)
const useLocationBtn = document.getElementById("useLocationBtn");
if (useLocationBtn) {
  useLocationBtn.addEventListener("click", function () {
    const status = document.getElementById("originStatus");
    status.textContent = "Waiting for your browser permission...";
    getPositionOnce(
      function (lat, lng) {
        document.getElementById("origin_lat").value = lat;
        document.getElementById("origin_lng").value = lng;
        status.textContent = "Search location added. Now click Search. It is used for this search only and is not saved.";
      },
      function (message) {
        status.textContent = message;
      }
    );
  });
}

// Indian city-to-area dropdowns
const searchForms = document.querySelectorAll("[data-location-map]");
searchForms.forEach(function (form) {
  const citySelect = form.querySelector("[name='city']");
  const areaSelect = form.querySelector("[name='area']");
  if (!citySelect || !areaSelect) return;

  let locationMap = {};
  try {
    locationMap = JSON.parse(form.dataset.locationMap || "{}");
  } catch (_) {
    locationMap = {};
  }

  function updateAreas() {
    const selectedArea = areaSelect.value;
    const areas = locationMap[citySelect.value] || [];
    areaSelect.innerHTML = '<option value="">Select area</option>';
    areas.forEach(function (area) {
      const option = document.createElement("option");
      option.value = area;
      option.textContent = area;
      if (area === selectedArea) option.selected = true;
      areaSelect.appendChild(option);
    });
  }

  citySelect.addEventListener("change", updateAreas);
});