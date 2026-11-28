import { useState } from "react";

const products = [
  ["Aurora Pro", "Tai nghe", 2490000, 0, "Tai nghe chụp tai cho góc nghe nhạc tại nhà."],
  ["Studio One", "Tai nghe", 1890000, 0, "Tai nghe có dây để theo dõi âm thanh khi thu."],
  ["Air Lite", "Tai nghe", 990000, 1, "Tai nghe không dây nhỏ gọn cho việc di chuyển."],
  ["Air Duo", "Tai nghe", 1490000, 1, "Tai nghe nhét tai đi kèm hộp sạc."],
  ["Pocket DAC", "DAC", 1290000, 2, "Bộ chuyển đổi USB nhỏ gọn cho tai nghe có dây."],
  ["Desktop DAC", "DAC", 3490000, 2, "DAC để bàn cho hệ thống nghe nhạc cá nhân."],
  ["Link Mini", "DAC", 790000, 2, "Adapter âm thanh USB-C cho điện thoại."],
  ["Balanced Cable", "Phụ kiện", 390000, 3, "Dây âm thanh cân bằng có vỏ bện."],
  ["Studio Link", "Phụ kiện", 490000, 3, "Dây nối âm thanh cho bàn làm việc."],
  ["Foam Tips", "Phụ kiện", 190000, 4, "Bộ đệm mút thay thế cho tai nghe nhét tai."],
  ["Travel Case", "Phụ kiện", 290000, 4, "Hộp cứng có khóa kéo để cất tai nghe."],
  ["Walnut Pair", "Loa", 4290000, 5, "Cặp loa bookshelf vân gỗ cho kệ nhạc."],
  ["Desk Monitor", "Loa", 3190000, 5, "Cặp loa kiểm âm nhỏ cho góc làm việc."],
  ["Room Stereo", "Loa", 5490000, 5, "Cặp loa stereo cho phòng nghe nhạc."],
] as const;

const categories = ["Tất cả", ...new Set(products.map((product) => product[1]))];
const currency = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });

export function ProductPhoto({ name, tile, thumbnail = false }: {
  name: string;
  tile: number;
  thumbnail?: boolean;
}) {
  return <div
    className={thumbnail ? "catalog-photo catalog-thumb" : "catalog-photo"}
    role="img"
    aria-label={`Ảnh minh họa ${name}`}
    style={{ backgroundPosition: `${(tile % 3) * 50}% ${tile < 3 ? 0 : 100}%` }}
  />;
}

export function OrderProductPhoto({ name }: { name: string }) {
  const product = products.find(([productName]) => productName === name);
  return product
    ? <ProductPhoto name={name} tile={product[3]} thumbnail />
    : <div className="product-icon" aria-hidden="true">♫</div>;
}

export function Catalog() {
  const [category, setCategory] = useState("Tất cả");
  const visible = products.filter((product) => category === "Tất cả" || product[1] === category);
  return <section className="page-content catalog">
    <p className="muted">Khám phá thiết bị âm thanh của cửa hàng giả lập. Giá và hình ảnh dùng để minh họa.</p>
    <div className="catalog-filters" role="group" aria-label="Lọc theo loại sản phẩm">
      {categories.map((value) => <button key={value} aria-pressed={category === value} onClick={() => setCategory(value)}>
        {value}
      </button>)}
    </div>
    <p className="muted" aria-live="polite">{visible.length} sản phẩm</p>
    <div className="catalog-grid">
      {visible.map(([name, group, price, tile, description]) => <article className="catalog-card" key={name}>
        <ProductPhoto name={name} tile={tile} />
        <div className="catalog-card-body">
          <small>{group}</small>
          <h3>{name}</h3>
          <p>{description}</p>
          <strong>{currency.format(price)}</strong>
        </div>
      </article>)}
    </div>
  </section>;
}
