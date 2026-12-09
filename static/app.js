// Manejo de agregar al carrito vía fetch y actualización del contador
document.addEventListener("DOMContentLoaded", function() {
  // enviar formularios "add-to-cart"
  document.querySelectorAll(".add-to-cart-form").forEach(form => {
    form.addEventListener("submit", function(e) {
      e.preventDefault();
      const data = new FormData(form);
      fetch("/add_to_cart", { method: "POST", body: data })
        .then(async res => {
          const json = await res.json();
          if (!res.ok) throw new Error(json.msg || "No se pudo agregar");
          return json;
        })
        .then(json => {
          if (json.ok) {
            updateCartCount();
            alert("Agregado al carrito");
          }
        })
        .catch(error => alert(error.message));
    });
  });

  function updateCartCount() {
    fetch("/cart_count").then(r => r.json()).then(j => {
      const el = document.getElementById("cart-count");
      if (el) el.textContent = j.count;
    });
  }
  updateCartCount();
});