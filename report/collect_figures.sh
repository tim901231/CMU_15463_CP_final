#!/bin/sh
# Copy the figures used by body.tex (and the slides) into report/figures/.
# Run from the project folder:  sh report/collect_figures.sh
set -e
F=report/figures
mkdir -p $F
cp results/exp2_iso400_avg2/viz/curves.png              $F/exp2_curves.png
cp results/exp2_iso400_avg2/viz/snapshots.png           $F/exp2_snapshots.png
cp results/exp2_iso400_avg2/viz/pattern_evolution.png   $F/exp2_pattern_evolution.png
cp results/board_eval_iso400/eval_exp2_iso400_avg2_best_errors.png  $F/board_errors_learned.png
cp results/board_eval_iso400/eval_baseline_random_K4_p3_errors.png  $F/board_errors_random.png
cp results/scene1_hat/scene_errors.png                  $F/scene1_errors.png
cp results/scene1_hat/object_mask.png                   $F/scene1_mask.png
cp results/scene1_hat/depth_comparison.png              $F/scene1_depth_comparison.png
cp results/scene1_hat/depth_closeup.png                 $F/scene1_depth_closeup.png
cp results/scene1_hat/3d_exp2_iso400_avg2_best_still.png $F/scene1_3d.png
cp results/scene2_cups/scene_errors.png                 $F/scene2_errors.png
cp results/scene2_cups/object_mask.png                  $F/scene2_mask.png
cp results/scene2_cups/depth_comparison.png             $F/scene2_depth_comparison.png
cp results/scene2_cups/depth_closeup.png                $F/scene2_depth_closeup.png
cp results/scene2_cups/3d_exp2_iso400_avg2_best_still.png $F/scene2_3d.png
echo "figures in $F:"; ls $F
# added: new scenes (the overview figure is made by a small script in the session; re-run it if scenes change)
cp results/scene3_figures/3d_exp2_iso400_avg2_best_still.png $F/scene3_3d.png
cp results/scene6_plane/plane_residuals.png             $F/scene6_plane_residuals.png
cp results/exp3_objects/viz/curves.png                  $F/exp3_curves.png
