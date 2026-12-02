import { Composition, Folder } from "remotion";
import { TestCard } from "./compositions/TestCard";
import { EXAMPLE_FRAMES, ExampleShort } from "./shorts/example/ExampleShort";

// Register each new short here: <Composition id="ShortNN" component={ShortNN} durationInFrames={...} ... />.
export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Folder name="Shorts">
        <Composition id="Example" component={ExampleShort} durationInFrames={EXAMPLE_FRAMES} fps={30} width={1080} height={1920} />
      </Folder>
      <Folder name="Dev">
        <Composition id="Test" component={TestCard} durationInFrames={90} fps={30} width={1080} height={1920} />
      </Folder>
    </>
  );
};
