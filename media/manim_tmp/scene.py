from manim import *

class DevOpsWorkflow(Scene):
    def construct(self):
        # Title of the animation
        title = Text("DevOps Workflow", font_size=50, color=WHITE).to_edge(UP)
        self.play(Write(title))
        self.wait(1)

        # Define the stages of the DevOps loop with their positions
        stages_data = [
            ("Plan", [3, 0, 0]),
            ("Code", [2, 2, 0]),
            ("Build", [0, 3, 0]),
            ("Test", [-2, 2, 0]),
            ("Release", [-3, 0, 0]),
            ("Deploy", [-2, -2, 0]),
            ("Operate", [0, -3, 0]),
            ("Monitor", [2, -2, 0]),
        ]

        # Create Mobjects for each stage (Circle for container, Text for label)
        stage_groups = []
        for name, pos in stages_data:
            stage_circle = Circle(radius=0.7, color=BLUE, fill_opacity=0.2, stroke_width=2).move_to(pos)
            stage_text = Text(name, font_size=24, color=WHITE).move_to(pos)
            stage_groups.append(VGroup(stage_circle, stage_text))

        # Animate the creation of all stages
        self.play(LaggedStart(*[FadeIn(stage) for stage in stage_groups], lag_ratio=0.2))
        self.wait(1)

        # Create arrows to show the continuous flow between stages
        arrows = VGroup()
        for i in range(len(stage_groups)):
            start_mobject = stage_groups[i]
            end_mobject = stage_groups[(i + 1) % len(stage_groups)] # Loop back to the first stage
            
            # Create arrow connecting the centers of the circles, with a buffer
            # to ensure it starts/ends at the edge of the circle.
            arrow = Arrow(
                start=start_mobject[0].get_center(), # [0] refers to the Circle within the VGroup
                end=end_mobject[0].get_center(),
                buff=start_mobject[0].radius + 0.05, # Radius of the circle + small buffer
                color=YELLOW,
                tip_length=0.2,
                stroke_width=4
            )
            arrows.add(arrow)

        # Animate the creation of the arrows
        self.play(Create(arrows), run_time=2)
        self.wait(2)