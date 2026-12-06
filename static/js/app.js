document.addEventListener("DOMContentLoaded", () => {
  // 1. Mobile Navigation Toggle
  const navToggle = document.querySelector("[data-mobile-nav-toggle]");
  const navMenu = document.querySelector("[data-mobile-nav-menu]");
  if (navToggle && navMenu) {
    navToggle.addEventListener("click", () => {
      navMenu.classList.toggle("hidden");
    });
  }

  // 2. Online vs In-Person Venue Fields Toggle (SCR-07)
  const onlineToggle = document.querySelector("[data-online-toggle]");
  const onlineFields = document.querySelector("[data-online-fields]");
  const venueFields = document.querySelector("[data-venue-fields]");
  const syncVenueVisibility = () => {
    if (!onlineToggle || !onlineFields || !venueFields) return;
    const isOnline = onlineToggle.checked;
    onlineFields.classList.toggle("hidden", !isOnline);
    venueFields.classList.toggle("hidden", isOnline);
  };
  if (onlineToggle) {
    syncVenueVisibility();
    onlineToggle.addEventListener("change", syncVenueVisibility);
  }

  // 3. Global Confirmation Modal Controller (MOD-01 / MOD-02)
  const modal = document.getElementById("confirm-modal");
  const modalTitle = document.getElementById("confirm-modal-title");
  const modalMessage = document.getElementById("confirm-modal-message");
  const modalTargetName = document.getElementById("confirm-modal-target");
  const modalForm = document.getElementById("confirm-modal-form");
  const modalSubmit = document.getElementById("confirm-modal-submit");
  const closeButtons = document.querySelectorAll("[data-confirm-modal-close]");

  const closeModal = () => {
    if (!modal) return;
    modal.classList.add("hidden");
    modal.classList.remove("flex");
  };

  document.querySelectorAll("[data-confirm-modal]").forEach((trigger) => {
    trigger.addEventListener("click", () => {
      if (!modal || !modalForm) return;
      modalTitle.textContent = trigger.dataset.modalTitle || "Confirm Action";
      modalMessage.textContent = trigger.dataset.modalMessage || "Are you sure you want to proceed?";
      const targetLabel = trigger.dataset.modalTarget || "";
      if (targetLabel) {
        modalTargetName.textContent = targetLabel;
        modalTargetName.classList.remove("hidden");
      } else {
        modalTargetName.classList.add("hidden");
      }
      modalForm.setAttribute("action", trigger.dataset.modalAction || "#");
      modalSubmit.textContent = trigger.dataset.modalConfirmText || "Confirm";
      modalSubmit.className =
        trigger.dataset.modalVariant === "teal" ? "btn-teal" : "btn-danger";

      modal.classList.remove("hidden");
      modal.classList.add("flex");
    });
  });

  closeButtons.forEach((btn) => btn.addEventListener("click", closeModal));
  if (modal) {
    modal.addEventListener("click", (event) => {
      if (event.target === modal) closeModal();
    });
  }
});
