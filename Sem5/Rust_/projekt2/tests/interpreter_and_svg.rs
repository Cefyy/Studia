use projekt2::errors::LogoError;
use projekt2::interpreter::Interpreter;
use projekt2::svg_backend::scene::SceneElement;
use projekt2::svg_backend::{SvgOptions, render_scene_to_string, save_scene_svg};
use std::fs;
use std::path::Path;

#[test]
fn execute_and_render_all_example_programs() {
    let examples_dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("examples");
    let mut files: Vec<_> = fs::read_dir(&examples_dir)
        .expect("examples/ directory should exist")
        .filter_map(|entry| entry.ok().map(|e| e.path()))
        .filter(|path| path.extension().and_then(|s| s.to_str()) == Some("logo"))
        .collect();
    files.sort();

    assert_eq!(files.len(), 7, "Expected 7 example programs");

    for path in &files {
        let name = path.display().to_string();
        let src = fs::read_to_string(path).unwrap_or_else(|e| panic!("Read failed {name}: {e}"));
        let mut interp = Interpreter::new().with_seed(42);
        interp
            .run_source(&src)
            .unwrap_or_else(|e| panic!("Execution failed for {name}: {e}"));

        let svg = render_scene_to_string(&interp.scene, &SvgOptions::default());
        assert!(svg.contains("<svg"), "Missing <svg in output of {name}");
        assert!(svg.contains("viewBox="), "Missing viewBox in output of {name}");
        assert!(svg.contains("<rect"), "Missing background <rect in output of {name}");

        if name.ends_with("choices.logo") {
            // 3 rozmiary × 5 smaków × 2 warianty (cone/cup) = 30 kombinacji
            assert_eq!(interp.stdout.len(), 30);
            assert_eq!(interp.stdout[0], "small vanilla cone");
            assert_eq!(interp.stdout[2], "small ultra chocolate cone");
            assert_eq!(interp.stdout[29], "large ginger cup");
            continue;
        }

        assert!(
            !interp.scene.elements.is_empty(),
            "Expected vector scene elements for {name}"
        );

        if name.ends_with("label_spiral.logo") {
            assert_eq!(interp.scene.elements.len(), 144);
            assert!(svg.contains("<text"), "Missing <text in {name}");
            assert!(svg.contains("transform="), "Missing transform= in {name}");
        }
        if name.ends_with("multi_turtle.logo") {
            assert_eq!(interp.scene.turtles.len(), 2);
            assert_eq!(interp.scene.elements.len(), 2);
            assert!(svg.contains("id=\"turtle-1\""));
            assert!(svg.contains("id=\"turtle-2\""));
        }
    }
}

#[test]
fn recursion_depth_limit_protects_stack() {
    let src = r#"
        to infinite :n
          infinite :n - 1
        end
        infinite 0
    "#;
    let mut interp = Interpreter::new();
    interp.env.set_max_recursion_depth(50);
    let err = interp.run_source(src).unwrap_err();
    assert!(matches!(err, LogoError::Runtime { .. }));
}

#[test]
fn division_by_zero_and_list_primitives() {
    let src = r#"
        print first [alpha beta gamma]
        print butfirst [alpha beta gamma]
        print sentence [a b] [c d]
        print emptyp []
    "#;
    let mut interp = Interpreter::new();
    interp.run_source(src).unwrap();
    assert_eq!(interp.stdout, vec!["alpha", "beta gamma", "a b c d", "true"]);

    let err = interp.run_source("print 10 / 0").unwrap_err();
    assert!(matches!(err, LogoError::DivisionByZero { .. }));
}

#[test]
fn turtle_coordinates_and_svg_mapping() {
    let src = r#"
        hideturtle
        fd 100
        rt 90
        fd 50
    "#;
    let mut interp = Interpreter::new();
    interp.run_source(src).unwrap();

    let turtle = interp.scene.turtle();
    assert!((turtle.x - 50.0).abs() < 1e-9);
    assert!((turtle.y - 100.0).abs() < 1e-9);
    assert!((turtle.heading - 90.0).abs() < 1e-9);

    assert_eq!(interp.scene.elements.len(), 1);
    match &interp.scene.elements[0] {
        SceneElement::Polyline { points, .. } => {
            assert_eq!(points.len(), 3);
            assert!((points[0].0 - 0.0).abs() < 1e-6 && (points[0].1 - 0.0).abs() < 1e-6);
            assert!((points[1].0 - 0.0).abs() < 1e-6 && (points[1].1 + 100.0).abs() < 1e-6);
            assert!((points[2].0 - 50.0).abs() < 1e-6 && (points[2].1 + 100.0).abs() < 1e-6);
        }
        other => panic!("Expected merged Polyline, got {other:?}"),
    }
}

#[test]
fn text_labels_and_svg_rotation() {
    let src = r#"
        hideturtle
        setcolor "crimson
        setlabelheight 24
        penup
        fd 20
        label "Vertical
        rt 90
        label "Horizontal
    "#;
    let mut interp = Interpreter::new();
    interp.run_source(src).unwrap();

    let svg = render_scene_to_string(&interp.scene, &SvgOptions::default());
    assert!(svg.contains("font-size=\"24.00\""));
    assert!(svg.contains("fill=\"crimson\""));
    // heading = 0° => rotate(-90.000), logo (0, 20) => svg (0, -20)
    assert!(svg.contains("translate(0.000, -20.000) rotate(-90.000)"));
    // heading = 90° => rotate = 0° (pominięte w transform)
    assert!(svg.contains("transform=\"translate(0.000, -20.000)\""));
    assert!(svg.contains("Vertical"));
    assert!(svg.contains("Horizontal"));
    assert!(svg.contains("</text>"));

    let out_path = std::env::temp_dir().join("projekt2_test_labels.svg");
    save_scene_svg(&interp.scene, &out_path, &SvgOptions::default()).unwrap();
    let on_disk = fs::read_to_string(&out_path).unwrap();
    assert!(on_disk.contains("<svg"));
    let _ = fs::remove_file(&out_path);
}
