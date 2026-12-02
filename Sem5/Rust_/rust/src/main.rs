use std::iter::successors;

fn bouncing_ball(h: f64,  bounce: f64,  window: f64) -> i32 {
    if h <= 0. || bounce <= 0. || bounce >= 1. || window >= h
    {
        -1
    }
    else 
    {
        successors(Some(h), |&new_h| Some(new_h*bounce)).take_while(|&new_h| new_h > window).count() as i32 * 2 -1

        
    }
}
#[cfg(test)]
mod tests {
    use super::*;

    fn testequal(h: f64,  bounce: f64,  window: f64, exp: i32) -> () {
    assert_eq!(bouncing_ball(h, bounce, window), exp)
    }
    #[test]
    fn test_1()
    {
        testequal(10.0, 0.6, 10.0, -1);
  
    }
    #[test]
    fn test_2() {
        testequal(40.0, 0.4, 10.0, 3);
  
    }

    #[test]
    fn test_3() {
        testequal(30.0, 0.66, 1.5, 15);
    }
    #[test]
    fn test_4()
    {
        testequal(3.0, 0.66, 1.5, 3);
  
    }
    #[test]
    fn test_5()
    {
       testequal(3.0, 1.5, 1.5, -1);

    }
}