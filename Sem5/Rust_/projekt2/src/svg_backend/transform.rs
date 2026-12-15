
#[inline]
pub fn logo_to_svg(x: f64, y: f64) -> (f64, f64) {
    (x, -y)
}


#[inline]
pub fn label_rotation_deg(heading_deg: f64) -> f64 {
    heading_deg - 90.0
}


#[derive(Debug, Clone, Copy, PartialEq)]
pub struct SvgTransform {
    pub translate_x: f64,
    pub translate_y: f64,
    pub rotate_deg: f64,
}

impl SvgTransform {
    pub fn for_label(svg_x: f64, svg_y: f64, heading_deg: f64) -> Self {
        Self {
            translate_x: svg_x,
            translate_y: svg_y,
            rotate_deg: label_rotation_deg(heading_deg),
        }
    }

    pub fn to_svg_attr(&self) -> String {
        let translate = format!(
            "translate({:.3}, {:.3})",
            clean_zero(self.translate_x),
            clean_zero(self.translate_y)
        );
        if self.rotate_deg.abs() > 1e-6 {
            format!("{translate} rotate({:.3})", clean_zero(self.rotate_deg))
        } else {
            translate
        }
    }
}


#[inline]
pub fn clean_zero(v: f64) -> f64 {
    if v.abs() < 1e-9 { 0.0 } else { v }
}

#[derive(Debug, Clone, Copy)]
pub struct BoundingBox {
    pub min_x: f64,
    pub min_y: f64,
    pub max_x: f64,
    pub max_y: f64,
    has_points: bool,
}

impl Default for BoundingBox {
    fn default() -> Self {
        Self::new()
    }
}

impl BoundingBox {
    pub fn new() -> Self {
        Self {
            min_x: f64::INFINITY,
            min_y: f64::INFINITY,
            max_x: f64::NEG_INFINITY,
            max_y: f64::NEG_INFINITY,
            has_points: false,
        }
    }

    pub fn expand_point(&mut self, x: f64, y: f64) {
        if !x.is_finite() || !y.is_finite() {
            return;
        }
        self.min_x = self.min_x.min(x);
        self.min_y = self.min_y.min(y);
        self.max_x = self.max_x.max(x);
        self.max_y = self.max_y.max(y);
        self.has_points = true;
    }

    pub fn expand_padded(&mut self, x: f64, y: f64, pad: f64) {
        self.expand_point(x - pad, y - pad);
        self.expand_point(x + pad, y + pad);
    }

    pub fn is_empty(&self) -> bool {
        !self.has_points
    }

    pub fn width(&self) -> f64 {
        if self.has_points {
            (self.max_x - self.min_x).max(1.0)
        } else {
            0.0
        }
    }

    pub fn height(&self) -> f64 {
        if self.has_points {
            (self.max_y - self.min_y).max(1.0)
        } else {
            0.0
        }
    }
}
