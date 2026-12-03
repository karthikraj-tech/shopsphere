import { Link } from "react-router-dom";
import { useCart } from "../context/CartContext";
import { formatPaise } from "../utils/currency";
import ProductImage from "./ProductImage";

export default function ProductCard({ product }) {
  const { addItem } = useCart();
  const outOfStock = product.stock <= 0;

  return (
    <article className="flex flex-col overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm transition hover:border-indigo-200 hover:shadow">
      <Link to={`/products/${product.slug}`} className="block aspect-[4/3] bg-slate-100">
        <ProductImage
          src={product.image_url}
          alt={product.name}
          className="h-full w-full object-cover"
        />
      </Link>

      <div className="flex flex-1 flex-col p-4">
        {product.category && (
          <span className="text-xs font-medium text-indigo-600">
            {product.category.name}
          </span>
        )}
        <Link
          to={`/products/${product.slug}`}
          className="mt-1 line-clamp-2 text-base font-semibold text-slate-900 hover:text-indigo-600"
        >
          {product.name}
        </Link>

        <div className="mt-2 flex items-center justify-between gap-2">
          <span className="text-lg font-bold text-slate-900">
            {formatPaise(product.price_paise)}
          </span>
          {outOfStock ? (
            <span className="rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-medium text-rose-700">
              Out of stock
            </span>
          ) : product.stock <= 5 ? (
            <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
              Only {product.stock} left
            </span>
          ) : (
            <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
              In stock
            </span>
          )}
        </div>

        <div className="mt-auto pt-4">
          <button
            type="button"
            disabled={outOfStock}
            onClick={() => addItem(product, 1)}
            className="w-full rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
          >
            {outOfStock ? "Out of Stock" : "Add to Cart"}
          </button>
        </div>
      </div>
    </article>
  );
}
