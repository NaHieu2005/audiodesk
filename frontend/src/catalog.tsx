import { useEffect, useRef, useState } from "react";
import { Camera, ExternalLink, Package, Plus, Search, X } from "lucide-react";
import snapshot from "./catalog-source.json";

const categories = ["Tất cả", "Chụp tai", "Nhét tai", "DAC", "Loa", "Phụ kiện"] as const;
type Category = (typeof categories)[number];
type PhotoCredit = NonNullable<(typeof snapshot.products)[number]["photo"]>;
type Product = {
  id: string;
  name: string;
  brand: string;
  category: Exclude<Category, "Tất cả">;
  price: number;
  description?: string;
  source?: string;
  photo?: PhotoCredit;
};

const demoProducts = [
  ["aurora-pro", "Aurora Pro", "Chụp tai", 2490000, 0, "Tai nghe chụp tai cho góc nghe nhạc tại nhà."],
  ["studio-one", "Studio One", "Chụp tai", 1890000, 0, "Tai nghe có dây để theo dõi âm thanh khi thu."],
  ["air-lite", "Air Lite", "Nhét tai", 990000, 1, "Tai nghe không dây nhỏ gọn cho việc di chuyển."],
  ["air-duo", "Air Duo", "Nhét tai", 1490000, 1, "Tai nghe nhét tai đi kèm hộp sạc."],
  ["pocket-dac", "Pocket DAC", "DAC", 1290000, 2, "Bộ chuyển đổi USB nhỏ gọn cho tai nghe có dây."],
  ["desktop-dac", "Desktop DAC", "DAC", 3490000, 2, "DAC để bàn cho hệ thống nghe nhạc cá nhân."],
  ["link-mini", "Link Mini", "DAC", 790000, 2, "Adapter âm thanh USB-C cho điện thoại."],
  ["balanced-cable", "Balanced Cable", "Phụ kiện", 390000, 3, "Dây âm thanh cân bằng có vỏ bện."],
  ["studio-link", "Studio Link", "Phụ kiện", 490000, 3, "Dây nối âm thanh cho bàn làm việc."],
  ["foam-tips", "Foam Tips", "Phụ kiện", 190000, 4, "Bộ đệm mút thay thế cho tai nghe nhét tai."],
  ["travel-case", "Travel Case", "Phụ kiện", 290000, 4, "Hộp cứng có khóa kéo để cất tai nghe."],
  ["walnut-pair", "Walnut Pair", "Loa", 4290000, 5, "Cặp loa bookshelf vân gỗ cho kệ nhạc."],
  ["desk-monitor", "Desk Monitor", "Loa", 3190000, 5, "Cặp loa kiểm âm nhỏ cho góc làm việc."],
  ["room-stereo", "Room Stereo", "Loa", 5490000, 5, "Cặp loa stereo cho phòng nghe nhạc."],
] as const;

const products: Product[] = [
  ...snapshot.products.map<Product>(({ id, name, brand, form, price, source, photo }) => ({
    id,
    name,
    brand,
    category: form === "in-ear" ? "Nhét tai" : "Chụp tai",
    price,
    source,
    photo: photo ?? undefined,
  })),
  ...demoProducts.map<Product>(([id, name, category, price, , description]) => ({
    id, name, brand: "AudioDesk Demo", category, price, description,
  })),
];

const currency = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });
const sourceIndex = "https://github.com/jaakkopasanen/AutoEq/blob/" + snapshot.revision + "/results/INDEX.md";
const referencePhotos: Partial<Record<Product["category"], PhotoCredit | null>> = {
  "Chụp tai": snapshot.products.find((item) => item.id === "sennheiser-hd-650")?.photo,
  "Nhét tai": snapshot.products.find((item) => item.id === "apple-airpods-pro-2")?.photo,
  DAC: snapshot.categoryPhotos["category-dac"],
  Loa: snapshot.categoryPhotos["category-speakers"],
  "Phụ kiện": snapshot.categoryPhotos["category-cables"],
};

function photoFor(product: Product) {
  return product.photo ?? (["foam-tips", "travel-case"].includes(product.id)
    ? null
    : referencePhotos[product.category]);
}

function searchKey(value: string) {
  return value.toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "")
    .replace(/đ/g, "d").replace(/[^a-z0-9]+/g, "");
}

function ProductPhoto({ product, thumbnail = false }: { product: Product; thumbnail?: boolean }) {
  const className = thumbnail ? "catalog-media catalog-thumb" : "catalog-media";
  const photo = photoFor(product);
  if (photo) {
    return <div className={className}>
      <img
        src={photo.path}
        alt={thumbnail ? "" : product.photo ? product.name : "Ảnh minh họa nhóm " + product.category}
        loading="lazy"
        decoding="async"
      />
    </div>;
  }
  return <div className={className + " catalog-placeholder"} aria-hidden="true">
    <Package size={thumbnail ? 20 : 32} />
  </div>;
}

export function OrderProductPhoto({ name }: { name: string }) {
  const product = products.find((entry) => entry.name === name);
  return product
    ? <ProductPhoto product={product} thumbnail />
    : <span className="product-icon" aria-hidden="true"><Package size={20} /></span>;
}

function ProductDetails({ product, onClose }: { product: Product; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const photo = photoFor(product);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);

  return <dialog className="product-dialog" ref={dialog} onClose={onClose} aria-labelledby="product-title">
    <form method="dialog" className="dialog-close">
      <button className="icon-button" aria-label="Đóng chi tiết sản phẩm"><X size={20} /></button>
    </form>
    <ProductPhoto product={product} />
    <div className="product-dialog-body">
      <span className="eyebrow">{product.brand} · {product.category}</span>
      <h2 id="product-title">{product.name}</h2>
      {product.description && <p>{product.description}</p>}
      <div className="product-dialog-price">
        <strong>{currency.format(product.price)}</strong>
        <small>Giá mô phỏng</small>
      </div>
      {product.source && <a href={product.source} target="_blank" rel="noreferrer" className="source-link">
        Hồ sơ mẫu trên AutoEq <ExternalLink size={14} aria-hidden="true" />
      </a>}
      {photo && <p className="photo-credit">
        {product.photo ? "Ảnh " : "Ảnh minh họa "}
        <a href={photo.source} target="_blank" rel="noreferrer">{photo.title}</a>
        {" "}của {photo.author},{" "}
        <a href={photo.licenseUrl} target="_blank" rel="noreferrer">{photo.license}</a>
        {photo.resized ? " (bản thu nhỏ)." : "."}
      </p>}
    </div>
  </dialog>;
}

export function Catalog() {
  const [category, setCategory] = useState<Category>("Tất cả");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("featured");
  const [selected, setSelected] = useState<Product | null>(null);
  const searchTerms = query.trim().split(/\s+/).map(searchKey).filter(Boolean);
  const visible = products.filter((product) =>
    (category === "Tất cả" || product.category === category) &&
    searchTerms.every((term) => searchKey([product.name, product.brand, product.category].join(" ")).includes(term)),
  );
  if (sort === "ascending") visible.sort((a, b) => a.price - b.price);
  if (sort === "descending") visible.sort((a, b) => b.price - a.price);

  return <section className="page-content catalog">
    <div className="collection-hero editorial-hero">
      <div className="editorial-body">
        <h2>Thiết bị âm thanh</h2>
        <p>Khám phá tai nghe, loa, DAC và phụ kiện. Giá hiển thị dùng cho cửa hàng demo.</p>
      </div>
    </div>
    <div className="catalog-controls">
      <div className="catalog-filters" role="group" aria-label="Lọc theo loại sản phẩm">
        {categories.map((value) => <button
          key={value}
          aria-pressed={category === value}
          onClick={() => setCategory(value)}
        >{value}</button>)}
      </div>
      <div className="catalog-tools">
        <div className="catalog-search">
          <Search size={18} aria-hidden="true" />
          <input
            aria-label="Tìm sản phẩm"
            placeholder="Tìm mẫu hoặc hãng"
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </div>
        <select aria-label="Sắp xếp sản phẩm" value={sort} onChange={(event) => setSort(event.target.value)}>
          <option value="featured">Mẫu được chọn</option>
          <option value="ascending">Giá thấp đến cao</option>
          <option value="descending">Giá cao đến thấp</option>
        </select>
      </div>
    </div>
    <p className="catalog-count" aria-live="polite">{visible.length} sản phẩm</p>
    {visible.length ? <div className="catalog-grid">
      {visible.map((product) => <article className="catalog-card" key={product.id}>
        <button
          className="catalog-card-button"
          aria-label={"Xem " + product.name}
          onClick={() => setSelected(product)}
        >
          <div className="catalog-card-image">
            <ProductPhoto product={product} />
            {!product.photo && photoFor(product) && <span className="image-tag"><Camera size={13} aria-hidden="true" /> Ảnh minh họa</span>}
          </div>
          <div className="catalog-card-body">
            <small>{product.brand} · {product.category}</small>
            <h3>{product.name}</h3>
            <div className="catalog-card-end">
              <strong>{currency.format(product.price)}</strong>
              <span className="catalog-open" aria-hidden="true"><Plus size={18} /></span>
            </div>
          </div>
        </button>
      </article>)}
    </div> : <div className="catalog-empty">
      <Search size={25} aria-hidden="true" />
      <h3>Không tìm thấy sản phẩm</h3>
      <p>Thử lại với tên ngắn hơn hoặc xem tất cả nhóm thiết bị.</p>
      <button onClick={() => { setCategory("Tất cả"); setQuery(""); }}>Xóa bộ lọc</button>
    </div>}
    <p className="catalog-credit">
      Mẫu tai nghe có nguồn từ <a href={sourceIndex} target="_blank" rel="noreferrer">AutoEq</a>.
      {" "}Tác giả và giấy phép ảnh được ghi trong chi tiết từng mẫu.
    </p>
    {selected && <ProductDetails product={selected} onClose={() => setSelected(null)} />}
  </section>;
}
