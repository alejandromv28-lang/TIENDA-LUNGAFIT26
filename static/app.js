// Manejo de agregar al carrito vía fetch y actualización del contador
document.addEventListener("DOMContentLoaded", function() {
  // enviar formularios "add-to-cart"
  document.querySelectorAll(".add-to-cart-form").forEach(form => {
    form.addEventListener("submit", function(e) {
      e.preventDefault();
      const data = new FormData(form);
      fetch("/add_to_cart", { method: "POST", body: data })
        .then(res => res.json())
        .then(json => {
          if (json.ok) {
            updateCartCount();
            alert("Producto agregado al carrito");
          } else {
            alert("Error al agregar: " + (json.msg || ""));
          }
        });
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