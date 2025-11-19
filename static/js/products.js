document.addEventListener("DOMContentLoaded", () => {
    const state = {
        currentPage: 1,
        totalPages: 1,
        filters: {},
        editingId: null,
    };

    const messageBox = document.getElementById("message");
    const filterForm = document.getElementById("filter-form");
    const resetFiltersBtn = document.getElementById("reset-filters");
    const tbody = document.getElementById("product-tbody");
    const prevPageBtn = document.getElementById("prev-page");
    const nextPageBtn = document.getElementById("next-page");
    const pageInfo = document.getElementById("page-info");
    const bulkDeleteBtn = document.getElementById("bulk-delete");
    const newProductBtn = document.getElementById("new-product");
    const productFormSection = document.getElementById("product-form-section");
    const productForm = document.getElementById("product-form");
    const cancelEditBtn = document.getElementById("cancel-edit");
    const formTitle = document.getElementById("form-title");

    async function fetchProducts(page = 1) {
        state.currentPage = page;
        const params = new URLSearchParams({ page: String(page) });

        Object.entries(state.filters).forEach(([key, value]) => {
            if (value !== "") {
                params.append(key, value);
            }
        });

        try {
            const res = await fetch(`/api/v1/products?${params.toString()}`);
            if (!res.ok) {
                throw new Error("Failed to load products");
            }
            const data = await res.json();
            renderProducts(data);
        } catch (error) {
            showMessage("Unable to load products. Please try again.", "error");
            console.error(error);
        }
    }

    function renderProducts(data) {
        const products = data.products || [];
        state.totalPages = data.total_pages || 1;

        if (products.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5">No products found.</td></tr>';
        } else {
            tbody.innerHTML = products
                .map((product) => {
                    const statusClass = product.is_active ? "active" : "inactive";
                    const statusLabel = product.is_active ? "Active" : "Inactive";
                    const safeDescription = product.description
                        ? escapeHtml(product.description)
                        : "<em>No description</em>";
                    return `
            <tr data-id="${product.id}">
                <td data-label="Name">${escapeHtml(product.name)}</td>
                <td data-label="SKU">${escapeHtml(product.sku)}</td>
                <td data-label="Description">${safeDescription}</td>
                <td data-label="Status"><span class="status-pill ${statusClass}">${statusLabel}</span></td>
                <td data-label="Actions" class="actions-cell">
                    <button type="button" class="neutral" data-action="edit">Update</button>
                    <button type="button" class="danger" data-action="delete">Delete</button>
                </td>
            </tr>
          `;
                })
                .join("");
        }

        pageInfo.textContent = `Page ${state.currentPage} of ${state.totalPages}`;
        prevPageBtn.disabled = state.currentPage <= 1;
        nextPageBtn.disabled = state.currentPage >= state.totalPages;
    }

    function escapeHtml(str) {
        return str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    function showMessage(text, type = "success") {
        messageBox.textContent = text;
        messageBox.className = `message ${type}`;
    }

    filterForm.addEventListener("submit", (event) => {
        event.preventDefault();
        const formData = new FormData(filterForm);
        state.filters = Object.fromEntries(formData.entries());
        fetchProducts(1);
    });

    resetFiltersBtn.addEventListener("click", () => {
        filterForm.reset();
        state.filters = {};
        fetchProducts(1);
    });

    prevPageBtn.addEventListener("click", () => {
        if (state.currentPage > 1) {
            fetchProducts(state.currentPage - 1);
        }
    });

    nextPageBtn.addEventListener("click", () => {
        if (state.currentPage < state.totalPages) {
            fetchProducts(state.currentPage + 1);
        }
    });

    tbody.addEventListener("click", async (event) => {
        const action = event.target.dataset.action;
        if (!action) return;

        const row = event.target.closest("tr");
        const productId = row?.dataset.id;
        if (!productId) return;

        if (action === "edit") {
            startEdit(row, productId);
        }

        if (action === "delete") {
            const confirmed = window.confirm(
                "Are you sure you want to delete this product?",
            );
            if (!confirmed) return;
            await deleteProduct(productId);
            await fetchProducts(state.currentPage);
        }
    });

    async function deleteProduct(productId) {
        try {
            const res = await fetch(`/api/v1/products/${productId}`, {
                method: "DELETE",
            });
            if (!res.ok) {
                throw new Error("Delete failed");
            }
            showMessage("Product deleted successfully.", "success");
        } catch (error) {
            console.error(error);
            showMessage("Failed to delete product.", "error");
        }
    }

    bulkDeleteBtn.addEventListener("click", async () => {
        const confirmed = window.confirm(
            "This will soft-delete all products. Continue?",
        );
        if (!confirmed) return;

        try {
            const res = await fetch("/api/v1/products", { method: "DELETE" });
            if (!res.ok) {
                throw new Error("Bulk delete failed");
            }
            const payload = await res.json();
            showMessage(`Deleted ${payload.deleted ?? 0} products.`, "success");
            await fetchProducts(1);
        } catch (error) {
            console.error(error);
            showMessage("Failed to bulk delete products.", "error");
        }
    });

    newProductBtn.addEventListener("click", () => {
        state.editingId = null;
        formTitle.textContent = "Add Product";
        productForm.reset();
        productForm.elements["is_active"].value = "true";
        productFormSection.style.display = "block";
    });

    cancelEditBtn.addEventListener("click", () => {
        productFormSection.style.display = "none";
        state.editingId = null;
    });

    function startEdit(row, productId) {
        state.editingId = productId;
        formTitle.textContent = "Update Product";
        productFormSection.style.display = "block";

        const cells = row.querySelectorAll("td");
        const [nameCell, skuCell, descriptionCell, statusCell] = cells;

        productForm.elements["name"].value = nameCell.textContent.trim();
        productForm.elements["sku"].value = skuCell.textContent.trim();
        const descEl = descriptionCell.querySelector("em");
        productForm.elements["description"].value = descEl
            ? ""
            : descriptionCell.textContent.trim();
        const isActive = statusCell
            .querySelector(".status-pill")
            ?.classList.contains("active");
        productForm.elements["is_active"].value = isActive ? "true" : "false";
    }

    productForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        const formData = new FormData(productForm);
        const payload = {
            name: formData.get("name").trim(),
            sku: formData.get("sku").trim(),
            description: formData.get("description")?.trim() || null,
            is_active: formData.get("is_active") === "true",
        };

        try {
            let res;
            if (state.editingId) {
                res = await fetch(`/api/v1/products/${state.editingId}`, {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload),
                });
            } else {
                res = await fetch("/api/v1/products", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload),
                });
            }

            if (!res.ok) {
                const errorPayload = await res.json().catch(() => ({}));
                const detail = errorPayload.detail || "Request failed";
                throw new Error(detail);
            }

            showMessage(
                `Product ${state.editingId ? "updated" : "created"} successfully.`,
                "success",
            );
            productForm.reset();
            productFormSection.style.display = "none";
            state.editingId = null;
            await fetchProducts(state.currentPage);
        } catch (error) {
            console.error(error);
            showMessage(error.message, "error");
        }
    });

    fetchProducts();
});
