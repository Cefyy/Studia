use crate::svg_backend::transform::logo_to_svg;
use std::collections::BTreeMap;

#[derive(Debug, Clone, PartialEq)]
pub enum SceneElement {
    Polyline {
        points: Vec<(f64, f64)>,
        color: String,
    },

    TextLabel {
        text: String,
        x: f64,
        y: f64,
        heading_deg: f64,
        font_size: f64,
        color: String,
    },
}

#[derive(Debug, Clone)]
pub struct TurtleState {
    pub x: f64,
    pub y: f64,
    pub heading: f64,
    pub pen_down: bool,
    pub pen_color: String,
    pub turtle_visible: bool,
    pub label_height: f64,
    last_polyline: Option<usize>,
}

impl Default for TurtleState {
    fn default() -> Self {
        Self {
            x: 0.0,
            y: 0.0,
            heading: 0.0,
            pen_down: true,
            pen_color: "black".to_string(),
            turtle_visible: true,
            label_height: 16.0,
            last_polyline: None,
        }
    }
}

#[derive(Debug, Clone)]
pub struct Scene {
    pub turtles: BTreeMap<usize, TurtleState>,
    pub active_turtle: usize,
    pub elements: Vec<SceneElement>,
}

impl Default for Scene {
    fn default() -> Self {
        Self::new()
    }
}

impl Scene {
    pub fn new() -> Self {
        let mut turtles = BTreeMap::new();
        turtles.insert(1, TurtleState::default());
        Self {
            turtles,
            active_turtle: 1,
            elements: Vec::new(),
        }
    }

    pub fn turtle(&self) -> &TurtleState {
        self.turtles
            .get(&self.active_turtle)
            .expect("active turtle must exist")
    }

    pub fn turtle_mut(&mut self) -> &mut TurtleState {
        self.turtles.entry(self.active_turtle).or_default()
    }

    pub fn set_turtle(&mut self, id: usize) {
        self.turtles.entry(id).or_default();
        self.active_turtle = id;
    }

    pub fn forward(&mut self, distance: f64) {
        let (x, y, heading) = {
            let t = self.turtle();
            (t.x, t.y, t.heading)
        };
        let rad = heading.to_radians();
        let new_x = x + distance * rad.sin();
        let new_y = y + distance * rad.cos();
        self.move_to(new_x, new_y);
    }

    pub fn back(&mut self, distance: f64) {
        self.forward(-distance);
    }

    pub fn right(&mut self, angle_deg: f64) {
        let t = self.turtle_mut();
        t.heading = normalize_heading(t.heading + angle_deg);
    }

    pub fn left(&mut self, angle_deg: f64) {
        let t = self.turtle_mut();
        t.heading = normalize_heading(t.heading - angle_deg);
    }

    pub fn move_to(&mut self, new_x: f64, new_y: f64) {
        let (old_x, old_y, pen_down) = {
            let t = self.turtle_mut();
            let old = (t.x, t.y);
            t.x = new_x;
            t.y = new_y;
            (old.0, old.1, t.pen_down)
        };

        if pen_down {
            let p1 = logo_to_svg(old_x, old_y);
            let p2 = logo_to_svg(new_x, new_y);
            self.push_segment(p1, p2);
        }
    }

    pub fn clear_screen(&mut self) {
        self.elements.clear();
        self.turtles.clear();
        self.turtles.insert(1, TurtleState::default());
        self.active_turtle = 1;
    }

    pub fn label(&mut self, text: String) {
        let (x, y, heading_deg, font_size, color) = {
            let t = self.turtle();
            let (sx, sy) = logo_to_svg(t.x, t.y);
            (
                sx,
                sy,
                t.heading,
                t.label_height.max(1.0),
                t.pen_color.clone(),
            )
        };

        self.elements.push(SceneElement::TextLabel {
            text,
            x,
            y,
            heading_deg,
            font_size,
            color,
        });
    }

    fn push_segment(&mut self, p1: (f64, f64), p2: (f64, f64)) {
        let (color, last_idx) = {
            let t = self.turtle();
            (t.pen_color.clone(), t.last_polyline)
        };

        if let Some(idx) = last_idx
            && let Some(SceneElement::Polyline {
                points,
                color: prev_color,
            }) = self.elements.get_mut(idx)
            && *prev_color == color
            && let Some(&(lx, ly)) = points.last()
            && (lx - p1.0).abs() < 1e-6
            && (ly - p1.1).abs() < 1e-6
        {
            points.push(p2);
            return;
        }

        let new_idx = self.elements.len();
        self.elements.push(SceneElement::Polyline {
            points: vec![p1, p2],
            color,
        });
        self.turtle_mut().last_polyline = Some(new_idx);
    }
}

pub fn normalize_heading(deg: f64) -> f64 {
    let m = deg % 360.0;
    if m < 0.0 { m + 360.0 } else { m }
}
