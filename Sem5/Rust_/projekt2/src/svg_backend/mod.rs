pub mod scene;
pub mod transform;

use crate::errors::LogoError;
use crate::svg_backend::scene::{Scene, SceneElement};
use crate::svg_backend::transform::{BoundingBox, SvgTransform, clean_zero, logo_to_svg};
use std::path::Path;
use svg::Document;
use svg::node::element::path::Data;
use svg::node::element::{Group, Path as SvgPath, Polygon, Rectangle, Text as SvgText};

/// Konfiguracja generowania wyjściowego dokumentu SVG.
#[derive(Debug, Clone, Copy)]
pub struct SvgOptions {
    pub width: Option<f64>,
    pub height: Option<f64>,
    pub margin: f64,
}

impl Default for SvgOptions {
    fn default() -> Self {
        Self {
            width: None,
            height: None,
            margin: 24.0,
        }
    }
}

/// Oblicza obejmujący `BoundingBox` dla wszystkich prymitywów sceny (w układzie SVG).
pub fn compute_scene_bounds(scene: &Scene) -> BoundingBox {
    let mut bbox = BoundingBox::new();

    for elem in &scene.elements {
        match elem {
            SceneElement::Polyline { points, .. } => {
                for &(x, y) in points {
                    bbox.expand_padded(x, y, 1.0);
                }
            }
            SceneElement::TextLabel {
                text,
                x,
                y,
                heading_deg,
                font_size,
                ..
            } => {
                // Przybliżony rozmiar napisu uwzględniający obrót, aby tekst nie wychodził poza viewBox
                let approx_len = (text.chars().count().max(1) as f64) * font_size * 0.65;
                let approx_h = font_size * 1.2;
                let rad = (heading_deg - 90.0).to_radians();
                let dx = approx_len * rad.cos();
                let dy = approx_len * rad.sin();
                bbox.expand_padded(*x, *y, approx_h);
                bbox.expand_padded(*x + dx, *y + dy, approx_h);
            }
        }
    }

    for turtle in scene.turtles.values() {
        if turtle.turtle_visible {
            let (tx, ty) = logo_to_svg(turtle.x, turtle.y);
            bbox.expand_padded(tx, ty, 12.0);
        }
    }

    bbox
}

/// Konwertuje scenę wektorową do dokumentu `svg::Document`.
pub fn render_scene_to_document(scene: &Scene, options: &SvgOptions) -> Document {
    let bbox = compute_scene_bounds(scene);

    let (vb_x, vb_y, vb_w, vb_h) = if bbox.is_empty() {
        let w = options.width.unwrap_or(500.0);
        let h = options.height.unwrap_or(500.0);
        (-w / 2.0, -h / 2.0, w, h)
    } else {
        let margin = options.margin.max(0.0);
        let min_x = bbox.min_x - margin;
        let min_y = bbox.min_y - margin;
        let content_w = bbox.width() + 2.0 * margin;
        let content_h = bbox.height() + 2.0 * margin;
        (min_x, min_y, content_w, content_h)
    };

    let out_w = options.width.unwrap_or(vb_w).max(1.0);
    let out_h = options.height.unwrap_or(vb_h).max(1.0);

    let mut doc = Document::new()
        .set("width", format!("{:.2}", out_w))
        .set("height", format!("{:.2}", out_h))
        .set(
            "viewBox",
            format!(
                "{:.2} {:.2} {:.2} {:.2}",
                clean_zero(vb_x),
                clean_zero(vb_y),
                vb_w,
                vb_h
            ),
        );

    let bg = Rectangle::new()
        .set("x", format!("{:.2}", clean_zero(vb_x)))
        .set("y", format!("{:.2}", clean_zero(vb_y)))
        .set("width", format!("{:.2}", vb_w))
        .set("height", format!("{:.2}", vb_h))
        .set("fill", "white");
    doc = doc.add(bg);

    for elem in &scene.elements {
        match elem {
            SceneElement::Polyline { points, color } => {
                if points.len() < 2 {
                    continue;
                }
                let mut data =
                    Data::new().move_to((clean_zero(points[0].0), clean_zero(points[0].1)));
                for &(x, y) in &points[1..] {
                    data = data.line_to((clean_zero(x), clean_zero(y)));
                }
                let path = SvgPath::new()
                    .set("fill", "none")
                    .set("stroke", color.as_str())
                    .set("stroke-width", "1.50")
                    .set("stroke-linecap", "round")
                    .set("stroke-linejoin", "round")
                    .set("d", data);
                doc = doc.add(path);
            }
            SceneElement::TextLabel {
                text,
                x,
                y,
                heading_deg,
                font_size,
                color,
            } => {
                let tf = SvgTransform::for_label(*x, *y, *heading_deg);
                let text_el = SvgText::new(text.clone())
                    .set("transform", tf.to_svg_attr())
                    .set("font-family", "sans-serif")
                    .set("font-size", format!("{:.2}", font_size))
                    .set("fill", color.as_str());
                doc = doc.add(text_el);
            }
        }
    }

    for (id, turtle) in &scene.turtles {
        if turtle.turtle_visible {
            let (tx, ty) = logo_to_svg(turtle.x, turtle.y);
            let turtle_poly = Polygon::new()
                .set("points", "0,-10 7,8 0,4 -7,8")
                .set("fill", "rgba(34, 139, 34, 0.75)")
                .set("stroke", "#145214")
                .set("stroke-width", "1.2");
            let turtle_group = Group::new()
                .set("id", format!("turtle-{id}"))
                .set(
                    "transform",
                    format!(
                        "translate({:.3}, {:.3}) rotate({:.3})",
                        clean_zero(tx),
                        clean_zero(ty),
                        clean_zero(turtle.heading)
                    ),
                )
                .add(turtle_poly);
            doc = doc.add(turtle_group);
        }
    }

    doc
}

/// Zwraca gotowy dokument SVG jako łańcuch znaków.
pub fn render_scene_to_string(scene: &Scene, options: &SvgOptions) -> String {
    render_scene_to_document(scene, options).to_string()
}

/// Zapisuje scenę wektorową do pliku `.svg`.
pub fn save_scene_svg(scene: &Scene, path: &Path, options: &SvgOptions) -> Result<(), LogoError> {
    let doc = render_scene_to_document(scene, options);
    svg::save(path, &doc)?;
    Ok(())
}
